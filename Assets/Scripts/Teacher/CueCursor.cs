using System;
using System.Collections.Generic;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Sıralı zaman işaretleri üzerinde ilerleyen imleç: her çağrıda, son çağrıdan bu yana zamanı gelmiş
    /// (t &lt;= now) işaretlerin indekslerini döndürür. Her işaret bir kez tetiklenir.
    /// Zaman geri giderse (ses başa sarıldı) imleç yeni konuma taşınır; geçmiş işaretler yeniden tetiklenmez.
    /// </summary>
    public sealed class CueCursor
    {
        private readonly float[] _times;
        private int _next;
        private float _lastTime = float.NegativeInfinity;

        public CueCursor(float[] sortedTimes)
        {
            _times = sortedTimes ?? Array.Empty<float>();
        }

        public int Count => _times.Length;

        /// <summary>Henüz tetiklenmemiş ilk işaretin indeksi.</summary>
        public int NextIndex => _next;

        public void Reset()
        {
            _next = 0;
            _lastTime = float.NegativeInfinity;
        }

        /// <summary>Zamanı gelen işaretleri <paramref name="fired"/> listesine ekler; eklenen sayıyı döndürür.</summary>
        public int Advance(float now, List<int> fired)
        {
            if (float.IsNaN(now))
            {
                return 0;
            }

            if (now < _lastTime)
            {
                // Geri sarma: now'dan sonraki ilk işarete atla.
                _next = 0;
                while (_next < _times.Length && _times[_next] <= now)
                {
                    _next++;
                }
                _lastTime = now;
                return 0;
            }

            _lastTime = now;
            int added = 0;
            while (_next < _times.Length && _times[_next] <= now)
            {
                fired?.Add(_next);
                _next++;
                added++;
            }
            return added;
        }
    }
}
