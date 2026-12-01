using System.Collections.Generic;
using UnityEngine;

namespace UmmanMekdep.Teacher
{
    /// <summary>
    /// Ad listesi -> (SkinnedMeshRenderer, blendshape indeksi) eşlemesi.
    /// Aynı ad birden fazla mesh'te varsa (ör. baş + dişler + dil) hepsi birlikte sürülür.
    /// Eksik adlar tek bir uyarıyla raporlanır; o adlara yazmak sessizce hiçbir şey yapmaz.
    /// </summary>
    public sealed class BlendShapeSet
    {
        private struct Binding
        {
            public SkinnedMeshRenderer Renderer;
            public int Index;
        }

        private readonly List<Binding>[] _bindings;
        private readonly string[] _names;

        public int Count => _names.Length;

        /// <summary>En az bir adın modelde bulunup bulunmadığı.</summary>
        public bool HasAny { get; }

        /// <summary>Modelde bulunamayan adlar.</summary>
        public IReadOnlyList<string> Missing { get; }

        private BlendShapeSet(string[] names, List<Binding>[] bindings, List<string> missing)
        {
            _names = names;
            _bindings = bindings;
            Missing = missing;
            for (int i = 0; i < bindings.Length; i++)
            {
                if (bindings[i].Count > 0)
                {
                    HasAny = true;
                    break;
                }
            }
        }

        public bool Has(int index) => index >= 0 && index < _bindings.Length && _bindings[index].Count > 0;

        public string NameAt(int index) => _names[index];

        /// <summary>Ağırlığı 0..1 aralığında yazar (Unity blendshape ölçeği 0..100).</summary>
        public void SetWeight01(int index, float weight01)
        {
            List<Binding> list = _bindings[index];
            float w = Mathf.Clamp01(weight01) * 100f;
            for (int i = 0; i < list.Count; i++)
            {
                Binding b = list[i];
                if (b.Renderer != null)
                {
                    b.Renderer.SetBlendShapeWeight(b.Index, w);
                }
            }
        }

        /// <summary>
        /// <paramref name="renderers"/> boşsa <paramref name="root"/> altındaki tüm SkinnedMeshRenderer'lar taranır.
        /// <paramref name="owner"/> uyarı mesajlarında bağlam olarak kullanılır.
        /// </summary>
        public static BlendShapeSet Find(
            IReadOnlyList<string> names,
            Transform root,
            SkinnedMeshRenderer[] renderers,
            Object owner,
            string ownerTag,
            bool logMissing = true)
        {
            SkinnedMeshRenderer[] targets = renderers != null && renderers.Length > 0
                ? renderers
                : (root != null ? root.GetComponentsInChildren<SkinnedMeshRenderer>(true) : new SkinnedMeshRenderer[0]);

            var nameArray = new string[names.Count];
            var bindings = new List<Binding>[names.Count];
            var missing = new List<string>();

            for (int n = 0; n < names.Count; n++)
            {
                nameArray[n] = names[n];
                bindings[n] = new List<Binding>(1);

                foreach (SkinnedMeshRenderer smr in targets)
                {
                    if (smr == null || smr.sharedMesh == null)
                    {
                        continue;
                    }
                    int index = smr.sharedMesh.GetBlendShapeIndex(names[n]);
                    if (index >= 0)
                    {
                        bindings[n].Add(new Binding { Renderer = smr, Index = index });
                    }
                }

                if (bindings[n].Count == 0)
                {
                    missing.Add(names[n]);
                }
            }

            if (logMissing)
            {
                if (targets.Length == 0)
                {
                    Debug.LogWarning($"[{ownerTag}] SkinnedMeshRenderer bulunamadı; yüz şekilleri sürülmeyecek (henüz model yok mu?).", owner);
                }
                else if (missing.Count > 0)
                {
                    Debug.LogWarning(
                        $"[{ownerTag}] Modelde {missing.Count}/{names.Count} blendshape eksik, bunlar atlanacak: {string.Join(", ", missing)}. " +
                        "Adlar docs/kilavuz.md ile harfi harfine aynı olmalı.",
                        owner);
                }
            }

            return new BlendShapeSet(nameArray, bindings, missing);
        }
    }

    /// <summary>Aynı uyarıyı bir bileşen ömrü boyunca yalnızca bir kez loglar.</summary>
    internal sealed class WarnOnce
    {
        private readonly HashSet<string> _seen = new HashSet<string>();

        public void Warn(string key, string message, Object context)
        {
            if (_seen.Add(key))
            {
                Debug.LogWarning(message, context);
            }
        }
    }
}
