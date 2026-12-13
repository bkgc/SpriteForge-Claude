// SpriteForge VFX player: put on a SpriteForge VFX prefab (the importer does it for specs with a "vfx" block).
// On enable it restarts the animation and any child ParticleSystems (sparks, smoke), then when the effect
// ends it destroys itself, disables itself (for pools) or keeps looping.
//   SpriteForgeVFX.Spawn(explosionPrefab, hitPoint);   // fire-and-forget at the exact collision frame
using UnityEngine;

namespace SpriteForge
{
    public class SpriteForgeVFX : MonoBehaviour
    {
        public enum EndAction { Destroy, Disable, Loop }

        public EndAction onEnd = EndAction.Destroy;
        [Tooltip("Effect length in seconds (set by the importer from the frame durations)")]
        public float duration = 0.5f;
        [Tooltip("Random horizontal flip for variety (good for impacts, dust and explosions)")]
        public bool randomFlipX = true;

        float timer;
        Animator animator;
        SpriteRenderer sr;

        public static SpriteForgeVFX Spawn(SpriteForgeVFX prefab, Vector3 position, Transform parent = null)
        {
            var fx = Instantiate(prefab, position, Quaternion.identity, parent);
            fx.onEnd = EndAction.Destroy;
            return fx;
        }

        void Awake()
        {
            animator = GetComponent<Animator>();
            sr = GetComponent<SpriteRenderer>();
        }

        void OnEnable()
        {
            timer = 0f;
            if (animator != null && animator.runtimeAnimatorController != null)
                animator.Play(0, 0, 0f);
            if (sr != null && randomFlipX)
                sr.flipX = Random.value < 0.5f;
            foreach (var ps in GetComponentsInChildren<ParticleSystem>())
            {
                ps.Clear(true);
                ps.Play(true);
            }
        }

        void Update()
        {
            if (onEnd == EndAction.Loop) return;
            timer += Time.deltaTime;
            if (timer < duration) return;
            foreach (var ps in GetComponentsInChildren<ParticleSystem>())
                if (ps.IsAlive(true)) return; // let sparks finish
            if (onEnd == EndAction.Destroy) Destroy(gameObject);
            else gameObject.SetActive(false);
        }
    }
}
