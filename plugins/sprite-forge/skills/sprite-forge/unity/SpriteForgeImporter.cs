// SpriteForge importer for Unity (2021.3 LTS or newer).
// Put this file in any "Editor" folder, e.g. Assets/SpriteForge/Editor/SpriteForgeImporter.cs
// (or run: python spriteforge.py install-unity <UnityProject>).
//
// Requires the "2D Sprite" package (com.unity.2d.sprite). It ships with the 2D templates;
// in 3D projects install it from Window > Package Manager > Unity Registry > 2D Sprite.
//
// What it does, automatically, when SpriteForge output is copied into Assets/:
//   <name>_sheet.png + <name>_sheet.json   -> Sprite (Multiple), Point filter, no compression,
//                                             sliced per frame (stable sprite IDs), 9-slice borders,
//                                             pivot + pixels-per-unit from "unity" in the spec,
//                                             one AnimationClip per animation (per-frame timing, loop) and an
//                                             Animator Controller with every clip as a state.
//   <name>_<state>.png (UI states, icons)  -> Sprite (Single), Point, no compression, 9-slice border,
//                                             Full Rect mesh, pivot + PPU.
//   <name>_tileset.png + .json             -> Sprite (Multiple) sliced into the 47 blob tiles,
//                                             named <name>_tile_<index>_m<mask>.
// Menus: Tools > SpriteForge > Reimport SpriteForge Assets
//        Tools > SpriteForge > UI > Setup Pixel-Perfect Canvas > 480x270 ... (Canvas Scaler + Pixel Perfect)
//        Tools > SpriteForge > UI > Create Sprite Atlas From Selected Folder (Point, no compression)
// UI specs (with a "ui" block) get AnimationClips that drive a UI Image instead of a SpriteRenderer.

#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.U2D.Sprites;
using UnityEngine;

namespace SpriteForge.EditorTools
{
    [Serializable] internal class SFRect { public int x, y, w, h; }
    [Serializable] internal class SFSize { public int w, h; }
    [Serializable] internal class SFFrame { public string filename; public SFRect frame; public int duration; }
    [Serializable] internal class SFTag { public string name; public int from; public int to; public float fps; public bool loop; public int row; }
    [Serializable] internal class SFUnity { public float ppu; public float[] pivot; }
    [Serializable] internal class SFUi { public int[] reference_resolution; public int grid; }
    [Serializable] internal class SFMeta
    {
        public string app; public string image; public SFSize size; public SFSize cell; public SFSize tile;
        public SFTag[] frameTags; public int[] unity_border_LBRT; public SFUnity unity; public SFUi ui;
        public string variant_of;
    }
    [Serializable] internal class SFTile { public int index, mask, x, y, w, h; }
    [Serializable] internal class SFDoc { public SFFrame[] frames; public SFTile[] tiles; public SFMeta meta; }

    internal enum SFKind { None, Sheet, Tileset, Single }

    internal class SFInfo
    {
        public SFKind kind;
        public string jsonPath;
        public string prefix;
        public SFDoc doc;

        public float Ppu => doc.meta.unity != null && doc.meta.unity.ppu > 0 ? doc.meta.unity.ppu : 100f;

        public Vector2 Pivot =>
            doc.meta.unity != null && doc.meta.unity.pivot != null && doc.meta.unity.pivot.Length == 2
                ? new Vector2(doc.meta.unity.pivot[0], doc.meta.unity.pivot[1])
                : new Vector2(0.5f, 0.5f);

        public bool HasBorder => doc.meta.unity_border_LBRT != null && doc.meta.unity_border_LBRT.Length == 4;

        public Vector4 Border => HasBorder
            ? new Vector4(doc.meta.unity_border_LBRT[0], doc.meta.unity_border_LBRT[1],
                          doc.meta.unity_border_LBRT[2], doc.meta.unity_border_LBRT[3])
            : Vector4.zero;
    }

    public class SpriteForgePostprocessor : AssetPostprocessor
    {
        // Bump when the import logic changes so Unity re-runs it.
        public override uint GetVersion() => 4;

        internal static SFInfo Identify(string assetPath)
        {
            if (!assetPath.EndsWith(".png", StringComparison.OrdinalIgnoreCase)) return null;
            string dir = Path.GetDirectoryName(assetPath) ?? "";
            string file = Path.GetFileNameWithoutExtension(assetPath);
            if (file.EndsWith("_preview", StringComparison.Ordinal)) return null;

            if (file.EndsWith("_sheet", StringComparison.Ordinal) || file.EndsWith("_tileset", StringComparison.Ordinal))
            {
                string json = Path.Combine(dir, file + ".json");
                SFDoc doc = Load(json);
                if (doc == null) return null;
                bool tiles = file.EndsWith("_tileset", StringComparison.Ordinal);
                return new SFInfo
                {
                    kind = tiles ? SFKind.Tileset : SFKind.Sheet,
                    jsonPath = json,
                    prefix = file.Substring(0, file.Length - (tiles ? "_tileset" : "_sheet").Length),
                    doc = doc,
                };
            }

            // Single-frame state / icon: <prefix>_<state>.png next to <prefix>_sheet.json (longest prefix wins).
            if (!Directory.Exists(dir)) return null;
            SFInfo best = null;
            foreach (string json in Directory.GetFiles(dir, "*_sheet.json"))
            {
                string p = Path.GetFileNameWithoutExtension(json);
                p = p.Substring(0, p.Length - "_sheet".Length);
                if (!file.StartsWith(p + "_", StringComparison.Ordinal)) continue;
                if (best != null && best.prefix.Length >= p.Length) continue;
                SFDoc doc = Load(json);
                if (doc != null) best = new SFInfo { kind = SFKind.Single, jsonPath = json, prefix = p, doc = doc };
            }
            return best;
        }

        internal static SFDoc Load(string jsonPath)
        {
            try
            {
                if (!File.Exists(jsonPath)) return null;
                SFDoc doc = JsonUtility.FromJson<SFDoc>(File.ReadAllText(jsonPath));
                if (doc == null || doc.meta == null || doc.meta.app != "SpriteForge") return null;
                return doc;
            }
            catch (Exception e)
            {
                Debug.LogWarning($"SpriteForge: cannot read {jsonPath}: {e.Message}");
                return null;
            }
        }

        void OnPreprocessTexture()
        {
            SFInfo info = Identify(assetPath);
            if (info == null) return;
            var ti = (TextureImporter)assetImporter;

            ti.textureType = TextureImporterType.Sprite;
            ti.spriteImportMode = info.kind == SFKind.Single ? SpriteImportMode.Single : SpriteImportMode.Multiple;
            ti.filterMode = FilterMode.Point;
            ti.textureCompression = TextureImporterCompression.Uncompressed;
            ti.mipmapEnabled = false;
            ti.alphaIsTransparency = true;
            ti.spritePixelsPerUnit = info.Ppu;

            var settings = new TextureImporterSettings();
            ti.ReadTextureSettings(settings);
            settings.spriteMeshType = SpriteMeshType.FullRect;
            settings.spriteAlignment = (int)SpriteAlignment.Custom;
            settings.spritePivot = info.Pivot;
            if (info.kind == SFKind.Single && info.HasBorder) settings.spriteBorder = info.Border;
            ti.SetTextureSettings(settings);

            if (info.kind == SFKind.Single) return;
            SliceSheet(ti, info);
        }

        static void SliceSheet(TextureImporter ti, SFInfo info)
        {
            var factory = new SpriteDataProviderFactories();
            factory.Init();
            ISpriteEditorDataProvider dp = factory.GetSpriteEditorDataProviderFromObject(ti);
            dp.InitSpriteEditorDataProvider();

            // keep existing sprite IDs (by name) so references survive re-imports
            var existing = new Dictionary<string, GUID>();
            foreach (SpriteRect r in dp.GetSpriteRects())
                if (!existing.ContainsKey(r.name)) existing[r.name] = r.spriteID;

            int texH = info.doc.meta.size != null ? info.doc.meta.size.h : 0;
            var rects = new List<SpriteRect>();

            if (info.kind == SFKind.Sheet && info.doc.frames != null)
            {
                foreach (SFFrame f in info.doc.frames)
                    rects.Add(MakeRect(f.filename, f.frame.x, f.frame.y, f.frame.w, f.frame.h, texH, info, existing));
            }
            else if (info.kind == SFKind.Tileset && info.doc.tiles != null)
            {
                foreach (SFTile t in info.doc.tiles)
                    rects.Add(MakeRect($"{info.prefix}_tile_{t.index:00}_m{t.mask}", t.x, t.y, t.w, t.h, texH, info, existing));
            }

            dp.SetSpriteRects(rects.ToArray());
#if UNITY_2021_2_OR_NEWER
            var ids = dp.GetDataProvider<ISpriteNameFileIdDataProvider>();
            if (ids != null)
                ids.SetNameFileIdPairs(rects.Select(r => new SpriteNameFileIdPair(r.name, r.spriteID)).ToList());
#endif
            dp.Apply();
        }

        static SpriteRect MakeRect(string name, int x, int y, int w, int h, int texH, SFInfo info,
                                   Dictionary<string, GUID> existing)
        {
            return new SpriteRect
            {
                name = name,
                // SpriteForge uses a top-left origin; Unity uses bottom-left.
                rect = new Rect(x, texH - y - h, w, h),
                alignment = SpriteAlignment.Custom,
                pivot = info.kind == SFKind.Tileset ? new Vector2(0.5f, 0.5f) : info.Pivot,
                border = info.kind == SFKind.Sheet ? info.Border : Vector4.zero,
                spriteID = existing.TryGetValue(name, out GUID id) ? id : GUID.Generate(),
            };
        }

        static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            var sheets = new List<string>();
            foreach (string path in imported)
            {
                string candidate = path;
                if (path.EndsWith("_sheet.json", StringComparison.Ordinal))
                    candidate = path.Substring(0, path.Length - ".json".Length) + ".png";
                SFInfo info = Identify(candidate);
                if (info != null && info.kind == SFKind.Sheet && File.Exists(candidate)) sheets.Add(candidate);
            }
            if (sheets.Count == 0) return;
            // Build clips after the import finishes (sprites must exist as sub-assets).
            EditorApplication.delayCall += () =>
            {
                foreach (string s in sheets.Distinct()) SpriteForgeAnimations.Build(s);
            };
        }
    }

    internal static class SpriteForgeAnimations
    {
        internal static void Build(string sheetPath)
        {
            SFInfo info = SpriteForgePostprocessor.Identify(sheetPath);
            if (info == null || info.kind != SFKind.Sheet || info.doc.frameTags == null) return;

            Dictionary<string, Sprite> sprites = AssetDatabase.LoadAllAssetRepresentationsAtPath(sheetPath)
                .OfType<Sprite>().GroupBy(s => s.name).ToDictionary(g => g.Key, g => g.First());
            if (sprites.Count == 0) return;

            string dir = Path.GetDirectoryName(sheetPath) ?? "Assets";
            string animDir = Path.Combine(dir, info.prefix + "_Animations").Replace('\\', '/');
            var clips = new List<AnimationClip>();

            foreach (SFTag tag in info.doc.frameTags)
            {
                int count = tag.to - tag.from + 1;
                if (count < 2) continue; // single-frame tags are UI states / icons, not animations
                if (!AssetDatabase.IsValidFolder(animDir))
                    AssetDatabase.CreateFolder(dir.Replace('\\', '/'), info.prefix + "_Animations");

                float fps = tag.fps > 0 ? tag.fps : 8f;
                // per-frame durations (ms) from the JSON: key poses can be held longer than fast frames
                bool variable = false;
                for (int i = 1; i < count; i++)
                    if (info.doc.frames[tag.from + i].duration != info.doc.frames[tag.from].duration) variable = true;
                string clipPath = $"{animDir}/{info.prefix}_{tag.name}.anim";
                AnimationClip clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(clipPath);
                bool isNew = clip == null;
                if (isNew) clip = new AnimationClip { name = $"{info.prefix}_{tag.name}" };
                clip.frameRate = variable ? 1000f : fps; // 1 ms sample grid keeps uneven timings exact

                var keys = new List<ObjectReferenceKeyframe>();
                float t = 0f;
                for (int i = 0; i < count; i++)
                {
                    SFFrame f = info.doc.frames[tag.from + i];
                    float dur = f.duration > 0 ? f.duration / 1000f : 1f / fps;
                    if (sprites.TryGetValue(f.filename, out Sprite sp))
                        keys.Add(new ObjectReferenceKeyframe { time = t, value = sp });
                    t += dur;
                }
                if (keys.Count == 0) continue;
                // hold the last frame for its full duration
                keys.Add(new ObjectReferenceKeyframe { time = t, value = keys[keys.Count - 1].value });

                // UI specs ("ui" block) animate a UI Image; everything else a SpriteRenderer.
                // (JsonUtility creates an empty SFUi when the block is missing, so test its fields.)
                SFUi ui = info.doc.meta.ui;
                bool isUi = ui != null && (ui.grid > 0 || (ui.reference_resolution != null && ui.reference_resolution.Length == 2));
                var binding = EditorCurveBinding.PPtrCurve("", isUi ? typeof(UnityEngine.UI.Image) : typeof(SpriteRenderer),
                                                           "m_Sprite");
                AnimationUtility.SetObjectReferenceCurve(clip, binding, keys.ToArray());
                AnimationClipSettings cs = AnimationUtility.GetAnimationClipSettings(clip);
                cs.loopTime = tag.loop;
                AnimationUtility.SetAnimationClipSettings(clip, cs);

                if (isNew) AssetDatabase.CreateAsset(clip, clipPath);
                else EditorUtility.SetDirty(clip);
                clips.Add(clip);
            }

            if (clips.Count > 0 && string.IsNullOrEmpty(info.doc.meta.variant_of))
            {
                string ctrlPath = $"{animDir}/{info.prefix}.controller";
                AnimatorController ctrl = AssetDatabase.LoadAssetAtPath<AnimatorController>(ctrlPath);
                if (ctrl == null) ctrl = AnimatorController.CreateAnimatorControllerAtPath(ctrlPath);
                AnimatorStateMachine sm = ctrl.layers[0].stateMachine;
                foreach (AnimationClip clip in clips)
                {
                    string stateName = clip.name.Substring(info.prefix.Length + 1);
                    ChildAnimatorState found = sm.states.FirstOrDefault(s => s.state.name == stateName);
                    if (found.state != null) found.state.motion = clip;
                    else sm.AddState(stateName).motion = clip;
                }
                if (sm.defaultState == null && sm.states.Length > 0) sm.defaultState = sm.states[0].state;
                EditorUtility.SetDirty(ctrl);
            }
            AssetDatabase.SaveAssets();
            Debug.Log($"SpriteForge: imported {info.prefix} ({clips.Count} animation clips)");
        }
    }

    internal static class SpriteForgeMenu
    {
        // ---------- Pixel-perfect UI canvas
        const string CanvasMenu = "Tools/SpriteForge/UI/Setup Pixel-Perfect Canvas/";
        [MenuItem(CanvasMenu + "320x180 (16:9)")] static void C320() => SetupCanvas(320, 180);
        [MenuItem(CanvasMenu + "480x270 (16:9)")] static void C480() => SetupCanvas(480, 270);
        [MenuItem(CanvasMenu + "640x360 (16:9)")] static void C640() => SetupCanvas(640, 360);
        [MenuItem(CanvasMenu + "180x320 (9:16 mobile)")] static void C180() => SetupCanvas(180, 320);
        [MenuItem(CanvasMenu + "270x480 (9:16 mobile)")] static void C270() => SetupCanvas(270, 480);
        [MenuItem(CanvasMenu + "360x640 (9:16 mobile)")] static void C360() => SetupCanvas(360, 640);

        // Selected canvases, or every root canvas in the open scenes.
        static void SetupCanvas(int w, int h)
        {
            var canvases = Selection.gameObjects.Select(g => g.GetComponentInParent<Canvas>())
                                    .Where(c => c != null).Select(c => c.rootCanvas).Distinct().ToList();
            if (canvases.Count == 0)
                canvases = UnityEngine.Object.FindObjectsOfType<Canvas>().Where(c => c.isRootCanvas).ToList();
            if (canvases.Count == 0)
            {
                EditorUtility.DisplayDialog("SpriteForge", "There is no Canvas in the open scene. Create one (GameObject > UI > Canvas) and run this again.", "OK");
                return;
            }
            foreach (Canvas c in canvases)
            {
                Undo.RecordObject(c, "SpriteForge pixel-perfect canvas");
                c.pixelPerfect = true;
                var scaler = c.GetComponent<UnityEngine.UI.CanvasScaler>();
                if (scaler == null) scaler = Undo.AddComponent<UnityEngine.UI.CanvasScaler>(c.gameObject);
                Undo.RecordObject(scaler, "SpriteForge pixel-perfect canvas");
                scaler.uiScaleMode = UnityEngine.UI.CanvasScaler.ScaleMode.ScaleWithScreenSize;
                scaler.referenceResolution = new Vector2(w, h);
                scaler.screenMatchMode = UnityEngine.UI.CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
                scaler.matchWidthOrHeight = w >= h ? 1f : 0f; // keep the short side's pixel scale
                scaler.referencePixelsPerUnit = 100f;          // SpriteForge UI sprites use PPU 100 -> 1 texel = 1 UI px
                EditorUtility.SetDirty(c);
            }
            Debug.Log($"SpriteForge: {canvases.Count} canvas(es) set to Scale With Screen Size {w}x{h} + Pixel Perfect. " +
                      "Use window sizes that are integer multiples of it (e.g. 1920x1080 = 4x 480x270).");
        }

        // ---------- Sprite Atlas for UI
        [MenuItem("Tools/SpriteForge/UI/Create Sprite Atlas From Selected Folder")]
        static void CreateAtlas()
        {
            string folder = AssetDatabase.GetAssetPath(Selection.activeObject);
            if (string.IsNullOrEmpty(folder) || !AssetDatabase.IsValidFolder(folder))
            {
                EditorUtility.DisplayDialog("SpriteForge", "Select the folder with your UI sprites in the Project window first.", "OK");
                return;
            }
            var atlas = new UnityEngine.U2D.SpriteAtlas();
            UnityEditor.U2D.SpriteAtlasExtensions.SetPackingSettings(atlas, new UnityEditor.U2D.SpriteAtlasPackingSettings
            {
                enableRotation = false, enableTightPacking = false, padding = 2, blockOffset = 1,
            });
            UnityEditor.U2D.SpriteAtlasExtensions.SetTextureSettings(atlas, new UnityEditor.U2D.SpriteAtlasTextureSettings
            {
                filterMode = FilterMode.Point, generateMipMaps = false, sRGB = true, readable = false,
            });
            UnityEditor.U2D.SpriteAtlasExtensions.SetPlatformSettings(atlas, new TextureImporterPlatformSettings
            {
                name = "DefaultTexturePlatform", textureCompression = TextureImporterCompression.Uncompressed,
                maxTextureSize = 2048, format = TextureImporterFormat.Automatic,
            });
            UnityEditor.U2D.SpriteAtlasExtensions.Add(atlas, new[] { AssetDatabase.LoadAssetAtPath<UnityEngine.Object>(folder) });
            string path = AssetDatabase.GenerateUniqueAssetPath($"{folder}/{Path.GetFileName(folder)}_UI.spriteatlas");
            AssetDatabase.CreateAsset(atlas, path);
            AssetDatabase.SaveAssets();
            Debug.Log($"SpriteForge: created {path} (Point, no compression, no rotation/tight packing, padding 2)");
        }

        [MenuItem("Tools/SpriteForge/Reimport SpriteForge Assets")]
        static void ReimportAll()
        {
            var paths = new HashSet<string>();
            foreach (string guid in AssetDatabase.FindAssets("t:Texture2D"))
            {
                string p = AssetDatabase.GUIDToAssetPath(guid);
                if (SpriteForgePostprocessor.Identify(p) != null) paths.Add(p);
            }
            foreach (string p in paths) AssetDatabase.ImportAsset(p, ImportAssetOptions.ForceUpdate);
            Debug.Log($"SpriteForge: reimported {paths.Count} textures");
        }
    }
}
#endif
