using System;
using System.Collections.Generic;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Zamanlı vizem listesinden, verilen bir zamandaki 15 vizem ağırlığını hesaplayan saf (Unity'siz) mantık.
    /// VisemeDriver bunu her karede AudioSource.time ile örnekler; EditMode testleri doğrudan kullanır.
    ///
    /// Model:
    ///  - Her işaret i, [t_i, t_{i+1}) aralığında "aktif"tir. Son işaret ses bitene kadar sürer.
    ///  - Komşu iki vizem arasındaki geçiş, sınır zamanı t_k etrafında simetrik bir çapraz geçiştir
    ///    (smoothstep). Genişlik = min(blendTime, önceki süre, sonraki süre). Böylece en fazla iki vizem
    ///    aynı anda etkindir, geçişler örtüşmez ve sınırda tam %50/%50 olur. Ağzın sesten biraz önce
    ///    şekil alması (koartikülasyon) doğaldır.
    ///  - Tepe ağırlığı süreye göre minWeight..maxWeight (varsayılan 0.6..0.9) arasındadır: hızlı konuşmadaki
    ///    kısa vizemler daha az, uzun/vurgulu vizemler daha çok açılır.
    /// </summary>
    public sealed class VisemeTimeline
    {
        public const float DefaultMinWeight = 0.6f;
        public const float DefaultMaxWeight = 0.9f;
        public const float DefaultBlendTime = 0.08f;

        /// <summary>Bu süre ve altındaki vizemler minWeight ile oynatılır (sn).</summary>
        public const float ShortDuration = 0.06f;

        /// <summary>Bu süre ve üstündeki vizemler maxWeight ile oynatılır (sn). Son vizem de böyle sayılır.</summary>
        public const float LongDuration = 0.20f;

        private readonly float[] _times;
        private readonly int[] _visemes;
        private readonly float[] _peaks;

        /// <summary>_halfWidths[k]: k. işaretin başladığı sınırdaki çapraz geçişin yarı genişliği.</summary>
        private readonly float[] _halfWidths;

        public int Count => _times.Length;
        public float MinWeight { get; }
        public float MaxWeight { get; }
        public float BlendTime { get; }

        /// <summary>İlk işaretin zamanı; işaret yoksa 0.</summary>
        public float StartTime => _times.Length > 0 ? _times[0] : 0f;

        /// <summary>Son işaretin zamanı; işaret yoksa 0.</summary>
        public float LastCueTime => _times.Length > 0 ? _times[_times.Length - 1] : 0f;

        public VisemeTimeline(
            IReadOnlyList<VisemeCue> cues,
            float minWeight = DefaultMinWeight,
            float maxWeight = DefaultMaxWeight,
            float blendTime = DefaultBlendTime)
        {
            MinWeight = Clamp01(Math.Min(minWeight, maxWeight));
            MaxWeight = Clamp01(Math.Max(minWeight, maxWeight));
            BlendTime = Math.Max(0f, blendTime);

            // Geçerli işaretleri kopyala ve kararlı sırala (paket zaten sıralı olsa bile güvenli olsun).
            var list = new List<VisemeCue>(cues?.Count ?? 0);
            if (cues != null)
            {
                for (int i = 0; i < cues.Count; i++)
                {
                    float t = cues[i].t;
                    if (!float.IsNaN(t) && !float.IsInfinity(t))
                    {
                        list.Add(cues[i]);
                    }
                }
            }
            StableSortByTime(list);

            int n = list.Count;
            _times = new float[n];
            _visemes = new int[n];
            _peaks = new float[n];
            _halfWidths = new float[n];

            for (int i = 0; i < n; i++)
            {
                _times[i] = list[i].t;
                int idx = TeacherNames.VisemeIndexOf(list[i].v);
                if (idx < 0)
                {
                    idx = TeacherNames.VisemeIndexOfIgnoreCase(list[i].v);
                }
                _visemes[i] = idx >= 0 ? idx : 0; // bilinmeyen -> sil
            }

            for (int i = 0; i < n; i++)
            {
                float duration = Duration(i);
                _peaks[i] = PeakWeightForDuration(duration, MinWeight, MaxWeight);

                float limit = BlendTime;
                limit = Math.Min(limit, duration);
                if (i > 0)
                {
                    limit = Math.Min(limit, Duration(i - 1));
                }
                _halfWidths[i] = 0.5f * Math.Max(0f, limit);
            }
        }

        /// <summary>İşaretin süresi; son işaret için <see cref="LongDuration"/>.</summary>
        public float Duration(int index)
        {
            return index + 1 < _times.Length ? _times[index + 1] - _times[index] : LongDuration;
        }

        public float CueTime(int index) => _times[index];

        public int CueViseme(int index) => _visemes[index];

        public float CuePeakWeight(int index) => _peaks[index];

        /// <summary>Süreye göre tepe ağırlığı (testler ve sürücü için açık).</summary>
        public static float PeakWeightForDuration(float duration, float minWeight, float maxWeight)
        {
            float k = (duration - ShortDuration) / (LongDuration - ShortDuration);
            return minWeight + (maxWeight - minWeight) * Clamp01(k);
        }

        /// <summary>
        /// <paramref name="time"/> anındaki ağırlıkları (0..1) <paramref name="weights"/> dizisine yazar.
        /// Dizi en az 15 elemanlı olmalı; indeksler <see cref="TeacherNames.VisemeCodes"/> sırasındadır.
        /// </summary>
        public void Sample(float time, float[] weights)
        {
            if (weights == null)
            {
                throw new ArgumentNullException(nameof(weights));
            }
            if (weights.Length < TeacherNames.VisemeCount)
            {
                throw new ArgumentException("weights en az 15 elemanlı olmalı.", nameof(weights));
            }

            Array.Clear(weights, 0, weights.Length);
            int n = _times.Length;
            if (n == 0 || float.IsNaN(time))
            {
                return;
            }

            int i = IndexAt(time);

            if (i < 0)
            {
                // İlk işaretten önce: yalnızca ilk sınırdaki geçişin ilk yarısı.
                float a = Blend(time, 0);
                weights[_visemes[0]] += a * _peaks[0];
                return;
            }

            // i işaretine giriş geçişi (sınır t_i).
            if (time < _times[i] + _halfWidths[i])
            {
                float a = Blend(time, i);
                weights[_visemes[i]] += a * _peaks[i];
                if (i > 0)
                {
                    weights[_visemes[i - 1]] += (1f - a) * _peaks[i - 1];
                }
                return;
            }

            // i+1 işaretine çıkış geçişi (sınır t_{i+1}).
            if (i + 1 < n && time > _times[i + 1] - _halfWidths[i + 1])
            {
                float a = Blend(time, i + 1);
                weights[_visemes[i + 1]] += a * _peaks[i + 1];
                weights[_visemes[i]] += (1f - a) * _peaks[i];
                return;
            }

            weights[_visemes[i]] += _peaks[i];
        }

        /// <summary>Verilen zamanda en yüksek ağırlıklı vizemin indeksi; hiçbiri yoksa -1.</summary>
        public int DominantVisemeAt(float time)
        {
            var w = new float[TeacherNames.VisemeCount];
            Sample(time, w);
            int best = -1;
            float bestW = 0f;
            for (int i = 0; i < w.Length; i++)
            {
                if (w[i] > bestW)
                {
                    bestW = w[i];
                    best = i;
                }
            }
            return best;
        }

        /// <summary>t_i &lt;= time olan son işaretin indeksi; time ilk işaretten önceyse -1.</summary>
        public int IndexAt(float time)
        {
            int lo = 0;
            int hi = _times.Length - 1;
            int result = -1;
            while (lo <= hi)
            {
                int mid = (lo + hi) >> 1;
                if (_times[mid] <= time)
                {
                    result = mid;
                    lo = mid + 1;
                }
                else
                {
                    hi = mid - 1;
                }
            }
            return result;
        }

        /// <summary>k. sınırdaki geçiş katsayısı: sınırdan önce 0, sınırda 0.5, sonra 1.</summary>
        private float Blend(float time, int k)
        {
            float h = _halfWidths[k];
            float center = _times[k];
            if (h <= 1e-5f)
            {
                return time >= center ? 1f : 0f;
            }
            float x = Clamp01((time - (center - h)) / (2f * h));
            return x * x * (3f - 2f * x); // smoothstep
        }

        private static float Clamp01(float v) => v < 0f ? 0f : (v > 1f ? 1f : v);

        private static void StableSortByTime(List<VisemeCue> list)
        {
            for (int i = 1; i < list.Count; i++)
            {
                VisemeCue item = list[i];
                int j = i - 1;
                while (j >= 0 && list[j].t > item.t)
                {
                    list[j + 1] = list[j];
                    j--;
                }
                list[j + 1] = item;
            }
        }
    }
}
