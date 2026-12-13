// SpriteForge hitstop: freeze the attacker's and the victim's animation for a few frames on contact so
// hits land with weight (beat 'em ups, fighting games, heavy weapons).
//   SpriteForgeHitstop.Freeze(0.06f, attackerAnimator, enemyAnimator);   // only these characters
//   SpriteForgeHitstop.FreezeAll(0.05f);                                   // whole game (Time.timeScale)
using System.Collections;
using UnityEngine;

namespace SpriteForge
{
    public class SpriteForgeHitstop : MonoBehaviour
    {
        static SpriteForgeHitstop runner;

        static SpriteForgeHitstop Runner()
        {
            if (runner == null)
            {
                var go = new GameObject("SpriteForgeHitstop") { hideFlags = HideFlags.HideAndDontSave };
                DontDestroyOnLoad(go);
                runner = go.AddComponent<SpriteForgeHitstop>();
            }
            return runner;
        }

        public static void Freeze(float seconds, params Animator[] animators)
        {
            Runner().StartCoroutine(FreezeRoutine(seconds, animators));
        }

        public static void FreezeAll(float seconds)
        {
            Runner().StartCoroutine(FreezeAllRoutine(seconds));
        }

        static IEnumerator FreezeRoutine(float seconds, Animator[] animators)
        {
            var speeds = new float[animators.Length];
            for (int i = 0; i < animators.Length; i++)
                if (animators[i] != null) { speeds[i] = animators[i].speed; animators[i].speed = 0f; }
            yield return new WaitForSecondsRealtime(seconds);
            for (int i = 0; i < animators.Length; i++)
                if (animators[i] != null) animators[i].speed = speeds[i];
        }

        static IEnumerator FreezeAllRoutine(float seconds)
        {
            float before = Time.timeScale;
            Time.timeScale = 0f;
            yield return new WaitForSecondsRealtime(seconds);
            Time.timeScale = before;
        }
    }
}
