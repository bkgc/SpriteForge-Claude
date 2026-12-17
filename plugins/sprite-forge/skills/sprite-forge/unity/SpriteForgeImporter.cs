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
//                                             named <name>_tile_<index>_m<mask>, plus a Rule Tile
//                                             (<name>_RuleTiles/) when the 2D Tilemap Extras package is present.
//   <name>_atlas.png + <name>_atlas.json   -> Sprite (Multiple) sliced into named sprites (interiors: floors,
//                                             wall rows, furniture with a bottom pivot) and Rule Tiles for
//                                             every floor and wall (SpriteForgeRuleTiles.cs). UI kit atlases
//                                             (kind "ui_kit") carry a 9-slice border per sprite and PPU 100.
// Menus: Tools > SpriteForge > Reimport SpriteForge Assets
//        Tools > SpriteForge > UI > Setup Pixel-Perfect Canvas > 480x270 ... (Canvas Scaler + Pixel Perfect)
//        Tools > SpriteForge > UI > Create Sprite Atlas From Selected Folder (Point, no compression)
// UI specs (with a "ui" block) get AnimationClips that drive a UI Image instead of a SpriteRenderer.
// VFX specs (with a "vfx" block) also get <name>_VFX.prefab: additive material for "blend": "additive",
// sorting layer GroundFX/VFX for "layer": "back"/"front", and the SpriteForgeVFX player.
// Magic sheets ("magic" block) have one clip per element ("fire", "ice"...) or, for phased spells,
// "<element>_initial" -> "<element>_loop" (chained in the controller) and "<element>_end" / "_impact";
// SpriteForgeVFX.PlayElement("ice") switches element and End() plays the end clip, then removes the effect.
//        Tools > SpriteForge > VFX > Create Pixel Spark Particles From Selected Sprite
// Background specs (with a "background" block) get <name>_BG.prefab: Tiled 3x wide for seamless layers,
// Background/Foreground sorting by depth, SpriteForgeParallax (pixel-snapped parallax and auto-scroll);
// seamless layer textures import with Wrap Mode U = Repeat for the SpriteForge/ScrollUV shader.
//        Tools > SpriteForge > Create Sorting Layers (Background, GroundFX, Characters, VFX, Foreground)
//        Tools > SpriteForge > Backgrounds > Setup Pixel Perfect Camera / Create Ambient Particles
//   <name>_sheet_normal.png / <name>_atlas_normal.png -> Normal map (Point, no compression), set as the
//                                             sheet's _NormalMap secondary texture for URP 2D lights.
// Character specs with "layers" also export <name>_<layer>_sheet.png (equipment, shadow) with the same frames;
//        Tools > SpriteForge > Characters > Add Layer Sheet To Selected Character... syncs them to the body.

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
    [Serializable] internal class SFFrame { public string filename; public SFRect frame; public int duration; public int[] hurtbox; public int[] hitbox; }
    [Serializable] internal class SFTag { public string name; public int from; public int to; public float fps; public bool loop; public int row; }
    [Serializable] internal class SFUnity { public float ppu; public float[] pivot; public string compression; public int max_size; }
    [Serializable] internal class SFUi { public int[] reference_resolution; public int grid; }
    [Serializable] internal class SFVfx { public string blend; public string layer; public bool phased; public string end_phase; public string[] elements; }
    [Serializable] internal class SFBackground { public float depth; public string role; public bool seamless; public float scroll; }
    // game-ready Animator layout written by sfgame.py: locomotion by Speed, actions by trigger, holds by bool,
    // death by Dead, one 2D blend tree (DirX, DirY) per action on directional sheets
    [Serializable] internal class SFAnimClip { public string tag; public float x, y; }
    [Serializable] internal class SFAnimState { public string name; public string role; public string param; public float speed; public SFAnimClip[] clips; }
    [Serializable] internal class SFAnimator { public string @default; public bool directional; public bool flip_x; public SFAnimState[] states; }
    [Serializable] internal class SFEvent { public string tag; public int frame; public string name; }
    [Serializable] internal class SFMeta
    {
        public string app; public string image; public SFSize size; public SFSize cell; public SFSize tile;
        public SFTag[] frameTags; public int[] unity_border_LBRT; public SFUnity unity; public SFUi ui; public SFVfx vfx;
        public SFBackground background;
        public SFAnimator animator; public SFEvent[] events;
        public string variant_of; public string layer_of; public string layer;
        public SFRuleTile[] rule_tiles;
        public string kind; public string role;
    }
    [Serializable] internal class SFTile { public int index, mask, variant, x, y, w, h; }
    [Serializable] internal class SFSprite { public string name; public int x, y, w, h; public float[] pivot; public int[] border; public int[] footprint; }
    [Serializable] internal class SFRule { public string[] sprites; public string output; public int[] neighbors; }
    [Serializable] internal class SFRuleTile { public string name; public string kind; public string @default; public SFRule[] rules; }
    [Serializable] internal class SFDoc { public SFFrame[] frames; public SFTile[] tiles; public SFSprite[] sprites; public SFMeta meta; }

    internal enum SFKind { None, Sheet, Tileset, Single, Atlas }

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
        public override uint GetVersion() => 12;

        internal static SFInfo Identify(string assetPath)
        {
            if (!assetPath.EndsWith(".png", StringComparison.OrdinalIgnoreCase)) return null;
            string dir = Path.GetDirectoryName(assetPath) ?? "";
            string file = Path.GetFileNameWithoutExtension(assetPath);
            if (file.EndsWith("_preview", StringComparison.Ordinal)) return null;
            if (NormalMapBase(assetPath) != null) return null; // imported as a normal map, see below

            if (file.EndsWith("_atlas", StringComparison.Ordinal))
            {
                string json = Path.Combine(dir, file + ".json");
                SFDoc doc = Load(json);
                if (doc == null || doc.sprites == null) return null;
                return new SFInfo
                {
                    kind = SFKind.Atlas, jsonPath = json,
                    prefix = file.Substring(0, file.Length - "_atlas".Length), doc = doc,
                };
            }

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

        // <name>_sheet_normal.png / <name>_atlas_normal.png next to their sheet or atlas (render --normals, or
        // "normal_map" in the spec or the game style): lighting data for URP 2D lights. Returns the base PNG path.
        internal static string NormalMapBase(string assetPath)
        {
            string file = Path.GetFileNameWithoutExtension(assetPath);
            if (!file.EndsWith("_normal", StringComparison.Ordinal)) return null;
            string baseFile = file.Substring(0, file.Length - "_normal".Length);
            if (!baseFile.EndsWith("_sheet", StringComparison.Ordinal) && !baseFile.EndsWith("_atlas", StringComparison.Ordinal))
                return null;
            string dir = Path.GetDirectoryName(assetPath) ?? "";
            string json = Path.Combine(dir, baseFile + ".json");
            return File.Exists(json) && Load(json) != null ? Path.Combine(dir, baseFile + ".png").Replace('\\', '/') : null;
        }

        void OnPreprocessTexture()
        {
            if (NormalMapBase(assetPath) != null)
            {
                var nti = (TextureImporter)assetImporter;
                nti.textureType = TextureImporterType.NormalMap;
                nti.filterMode = FilterMode.Point;
                nti.textureCompression = TextureImporterCompression.Uncompressed;
                nti.mipmapEnabled = false;
                nti.convertToNormalmap = false;
                nti.wrapMode = TextureWrapMode.Clamp;
                return;
            }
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
            SFBackground bgm = info.doc.meta.background;
            bool repeat = bgm != null && !string.IsNullOrEmpty(bgm.role) && bgm.seamless && bgm.role != "prop";
            // seamless background layers repeat horizontally (UV scrolling with SpriteForge/ScrollUV)
            ti.wrapModeU = repeat ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
            ti.wrapModeV = TextureWrapMode.Clamp;

            var settings = new TextureImporterSettings();
            ti.ReadTextureSettings(settings);
            settings.spriteMeshType = SpriteMeshType.FullRect;
            settings.spriteAlignment = (int)SpriteAlignment.Custom;
            settings.spritePivot = info.Pivot;
            if (info.kind == SFKind.Single && info.HasBorder) settings.spriteBorder = info.Border;
            ti.SetTextureSettings(settings);

            SpriteForgeMobile.Apply(ti, info);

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
            else if (info.kind == SFKind.Atlas && info.doc.sprites != null)
            {
                foreach (SFSprite sp in info.doc.sprites)
                {
                    SpriteRect r = MakeRect(sp.name, sp.x, sp.y, sp.w, sp.h, texH, info, existing);
                    if (sp.pivot != null && sp.pivot.Length == 2) r.pivot = new Vector2(sp.pivot[0], sp.pivot[1]);
                    // per-sprite 9-slice border, Unity order L, B, R, T (UI kit buttons, bars, frames, panels)
                    if (sp.border != null && sp.border.Length == 4)
                        r.border = new Vector4(sp.border[0], sp.border[1], sp.border[2], sp.border[3]);
                    rects.Add(r);
                }
            }

            dp.SetSpriteRects(rects.ToArray());
            SpriteForgeNormalMaps.Assign(dp, ti.assetPath);
            // floor furniture: the physics shape is its footprint (the base you bump into in a 3/4 view),
            // so a PolygonCollider2D or a Tilemap Collider 2D blocks the feet, not the whole picture
            if (info.kind == SFKind.Atlas && info.doc.sprites != null)
            {
                var outlines = dp.GetDataProvider<ISpritePhysicsOutlineDataProvider>();
                if (outlines != null)
                    foreach (SFSprite sp in info.doc.sprites)
                    {
                        if (sp.footprint == null || sp.footprint.Length != 4) continue;
                        SpriteRect r = rects.FirstOrDefault(x => x.name == sp.name);
                        if (r == null) continue;
                        // outline points are pixels from the centre of the sprite rect, y up
                        float l = sp.footprint[0] - sp.w / 2f, rt = sp.footprint[0] + sp.footprint[2] - sp.w / 2f;
                        float top = sp.h / 2f - sp.footprint[1], bot = sp.h / 2f - (sp.footprint[1] + sp.footprint[3]);
                        outlines.SetOutlines(r.spriteID, new List<Vector2[]>
                            { new[] { new Vector2(l, bot), new Vector2(l, top), new Vector2(rt, top), new Vector2(rt, bot) } });
                        outlines.SetTolerance(r.spriteID, 0f);
                    }
            }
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
                pivot = info.kind == SFKind.Tileset || info.kind == SFKind.Atlas ? new Vector2(0.5f, 0.5f) : info.Pivot,
                border = info.kind == SFKind.Sheet ? info.Border : Vector4.zero,
                spriteID = existing.TryGetValue(name, out GUID id) ? id : GUID.Generate(),
            };
        }

        static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            SpriteForgeNormalMaps.AfterImport(imported);
            var sheets = new List<string>();
            var ruleSources = new List<string>();
            foreach (string path in imported)
            {
                string candidate = path;
                if (path.EndsWith("_sheet.json", StringComparison.Ordinal) || path.EndsWith("_atlas.json", StringComparison.Ordinal)
                    || path.EndsWith("_tileset.json", StringComparison.Ordinal))
                    candidate = path.Substring(0, path.Length - ".json".Length) + ".png";
                SFInfo info = Identify(candidate);
                if (info == null || !File.Exists(candidate)) continue;
                if (info.kind == SFKind.Sheet) sheets.Add(candidate);
                if ((info.kind == SFKind.Atlas || info.kind == SFKind.Tileset) && info.doc.meta.rule_tiles != null
                    && info.doc.meta.rule_tiles.Length > 0) ruleSources.Add(candidate);
            }
            if (sheets.Count == 0 && ruleSources.Count == 0) return;
            // Build clips and Rule Tiles after the import finishes (sprites must exist as sub-assets).
            EditorApplication.delayCall += () =>
            {
                foreach (string s in sheets.Distinct()) SpriteForgeAnimations.Build(s);
                foreach (string s in ruleSources.Distinct()) SpriteForgeRuleTiles.Build(s);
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

            SFAnimator am = info.doc.meta.animator;
            bool game = am != null && am.states != null && am.states.Length > 0;
            var animTags = new HashSet<string>(game ? am.states.SelectMany(st => st.clips ?? new SFAnimClip[0]).Select(c => c.tag)
                                                    : Enumerable.Empty<string>());
            var clipByTag = new Dictionary<string, AnimationClip>();
            foreach (SFTag tag in info.doc.frameTags)
            {
                int count = tag.to - tag.from + 1;
                // single-frame tags are UI states / icons, not animations (unless the Animator layout uses them)
                if (count < 2 && !animTags.Contains(tag.name)) continue;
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
                var frameTimes = new float[count];
                float t = 0f;
                for (int i = 0; i < count; i++)
                {
                    SFFrame f = info.doc.frames[tag.from + i];
                    float dur = f.duration > 0 ? f.duration / 1000f : 1f / fps;
                    frameTimes[i] = t;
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

                // gameplay events (strike, spawn, hit, ground...) land on their exact frame and call
                // SpriteForgeEvent(name) on the GameObject (SpriteForgeCharacter forwards them)
                var evs = new List<AnimationEvent>();
                if (info.doc.meta.events != null && !isUi)
                    foreach (SFEvent e in info.doc.meta.events)
                        if (e.tag == tag.name && e.frame >= 0 && e.frame < count)
                            evs.Add(new AnimationEvent { time = frameTimes[e.frame], functionName = "SpriteForgeEvent",
                                                         stringParameter = e.name });
                AnimationUtility.SetAnimationEvents(clip, evs.ToArray());

                if (isNew) AssetDatabase.CreateAsset(clip, clipPath);
                else EditorUtility.SetDirty(clip);
                clips.Add(clip);
                clipByTag[tag.name] = clip;
            }

            // recolour variants and equipment layers follow the base sheet's Animator: no controller of their own
            if (clips.Count > 0 && string.IsNullOrEmpty(info.doc.meta.variant_of) && string.IsNullOrEmpty(info.doc.meta.layer_of))
            {
                string ctrlPath = $"{animDir}/{info.prefix}.controller";
                AnimatorController ctrl = AssetDatabase.LoadAssetAtPath<AnimatorController>(ctrlPath);
                if (ctrl == null) ctrl = AnimatorController.CreateAnimatorControllerAtPath(ctrlPath);
                AnimatorStateMachine sm = ctrl.layers[0].stateMachine;
                bool built = game && SpriteForgeGameAnimator.Build(ctrl, info, clipByTag);
                if (built) SpriteForgeGameAnimator.BuildCharacterPrefab(info, animDir, ctrl, sprites);
                foreach (AnimationClip clip in built ? new List<AnimationClip>() : clips)
                {
                    string stateName = clip.name.Substring(info.prefix.Length + 1);
                    ChildAnimatorState found = sm.states.FirstOrDefault(s => s.state.name == stateName);
                    if (found.state != null) found.state.motion = clip;
                    else sm.AddState(stateName).motion = clip;
                }
                if (sm.defaultState == null && sm.states.Length > 0) sm.defaultState = sm.states[0].state;

                SFVfx vfx = info.doc.meta.vfx; // JsonUtility leaves empty strings when the block is missing
                // phased magic (intro, loop, end): each "<element>_initial" flows into "<element>_loop" by itself,
                // so a spell only needs Play("<element>_initial") and later the end clip
                if (vfx != null && vfx.phased)
                    foreach (ChildAnimatorState cs in sm.states)
                    {
                        if (!cs.state.name.EndsWith("_initial", StringComparison.Ordinal)) continue;
                        string loopName = cs.state.name.Substring(0, cs.state.name.Length - "_initial".Length) + "_loop";
                        AnimatorState loopState = sm.states.Select(x => x.state).FirstOrDefault(x => x.name == loopName);
                        if (loopState == null || cs.state.transitions.Any(tr => tr.destinationState == loopState)) continue;
                        AnimatorStateTransition tr2 = cs.state.AddTransition(loopState);
                        tr2.hasExitTime = true;
                        tr2.exitTime = 1f;
                        tr2.duration = 0f;
                        tr2.hasFixedDuration = true;
                    }
                EditorUtility.SetDirty(ctrl);

                if (vfx != null && (!string.IsNullOrEmpty(vfx.blend) || !string.IsNullOrEmpty(vfx.layer)))
                    SpriteForgeVfxPrefab.Build(info, animDir, ctrl, clips, sprites);
            }
            SFBackground bg = info.doc.meta.background;
            if (bg != null && !string.IsNullOrEmpty(bg.role) && string.IsNullOrEmpty(info.doc.meta.variant_of))
            {
                AnimatorController bgCtrl = clips.Count > 0
                    ? AssetDatabase.LoadAssetAtPath<AnimatorController>($"{animDir}/{info.prefix}.controller") : null;
                SpriteForgeBackgroundPrefab.Build(info, dir.Replace('\\', '/'), bgCtrl, sprites);
            }
            AssetDatabase.SaveAssets();
            Debug.Log($"SpriteForge: imported {info.prefix} ({clips.Count} animation clips)");
        }
    }

    // Game-ready Animator for character sheets (meta.animator from sfgame.py):
    //   Speed (float)      idle -> walk -> run by thresholds (0.1 walk, 0.6 run): set it to |velocity| / maxSpeed
    //   DirX, DirY (float) facing; directional sheets get one 2D blend tree per action on these
    //   <Action> (trigger) one-shot actions (Attack, Cast, Hurt, Jump...) from Any State, back to idle when done
    //   <Hold> (bool)      looping holds (Stun, Block): stay while true
    //   Dead (bool)        death from Any State; nothing interrupts it until Dead is false again
    // SpriteForgeCharacter (Runtime/) drives these parameters and receives the clips' gameplay events.
    // ---------- mobile import settings (unity.compression / unity.max_size in the JSON, or the game style)
    internal static class SpriteForgeMobile
    {
        internal static readonly string[] Platforms = { "Android", "iPhone" };

        internal static int NextPow2(int v) { int p = 32; while (p < v && p < 16384) p <<= 1; return p; }

        // null = leave the platform alone (no override written)
        internal static TextureImporterFormat? Format(string mode, int side)
        {
            switch (mode)
            {
                case "auto": return side >= 512 ? TextureImporterFormat.ASTC_4x4 : TextureImporterFormat.RGBA32;
                case "astc4": return TextureImporterFormat.ASTC_4x4;
                case "astc6": return TextureImporterFormat.ASTC_6x6;
                case "etc2": return TextureImporterFormat.ETC2_RGBA8;
                case "rgba32": return TextureImporterFormat.RGBA32;
                default: return null;
            }
        }

        internal static void Apply(TextureImporter ti, SFInfo info)
        {
            SFMeta m = info.doc.meta;
            int side = m.size != null ? Math.Max(m.size.w, m.size.h) : 0;
            // never let Unity's default 2048 cap shrink a big sheet: pixel art can't survive a downscale
            int fit = side > 0 ? Mathf.Clamp(NextPow2(side), 2048, 16384) : 2048;
            ti.maxTextureSize = fit;
            string mode = m.unity != null ? m.unity.compression : null;
            if (string.IsNullOrEmpty(mode) || mode == "none") return; // keep the user's own platform overrides
            TextureImporterFormat? fmt = Format(mode, side);
            if (fmt == null) { Debug.LogWarning($"SpriteForge: unknown unity.compression '{mode}' in {info.jsonPath}"); return; }
            foreach (string platform in Platforms)
            {
                TextureImporterPlatformSettings ps = ti.GetPlatformTextureSettings(platform);
                ps.overridden = true;
                ps.maxTextureSize = fit;
                ps.format = fmt.Value;
                ps.textureCompression = fmt.Value == TextureImporterFormat.RGBA32
                    ? TextureImporterCompression.Uncompressed : TextureImporterCompression.CompressedHQ;
                ps.compressionQuality = 100;
                ti.SetPlatformTextureSettings(ps);
            }
        }

        internal static string Category(SFInfo info)
        {
            SFMeta m = info.doc.meta;
            string role = m.role ?? "";
            string kind = m.kind ?? "";
            // JsonUtility fills missing blocks with empty objects, so test their contents, not null
            bool ui = m.ui != null && m.ui.reference_resolution != null && m.ui.reference_resolution.Length > 0;
            if (ui || kind == "ui_kit" || role == "ui" || (m.unity_border_LBRT != null && m.unity_border_LBRT.Length == 4))
                return "UI";
            bool vfx = m.vfx != null && (!string.IsNullOrEmpty(m.vfx.blend) || !string.IsNullOrEmpty(m.vfx.layer));
            if (vfx || role == "vfx") return "VFX";
            if (info.kind == SFKind.Tileset || kind.EndsWith("_atlas", StringComparison.Ordinal) || role == "background"
                || (m.background != null && !string.IsNullOrEmpty(m.background.role)))
                return "Environment";
            return "Characters";
        }

        [MenuItem("Tools/SpriteForge/Build Game Sprite Atlases (Characters, Environment, UI, VFX)")]
        static void BuildGameAtlases()
        {
            const string root = "Assets/SpriteForgeAtlases";
            const int atlasMax = 2048; // the safe size on every phone
            var groups = new Dictionary<string, List<UnityEngine.Object>>();
            var modes = new Dictionary<string, string>();
            int skipped = 0;
            foreach (string guid in AssetDatabase.FindAssets("t:Texture2D"))
            {
                string p = AssetDatabase.GUIDToAssetPath(guid);
                if (p.StartsWith(root + "/", StringComparison.Ordinal)) continue;
                SFInfo info = SpriteForgePostprocessor.Identify(p);
                if (info == null) continue;
                SFMeta m = info.doc.meta;
                bool repeat = m.background != null && m.background.seamless && m.background.role != "prop";
                int side = m.size != null ? Math.Max(m.size.w, m.size.h) : 0;
                if (repeat || side > atlasMax) { skipped++; continue; } // scrolling layers and huge sheets stay as they are
                string cat = Category(info);
                if (!groups.TryGetValue(cat, out var list)) groups[cat] = list = new List<UnityEngine.Object>();
                list.Add(AssetDatabase.LoadAssetAtPath<Texture2D>(p));
                if (m.unity != null && !string.IsNullOrEmpty(m.unity.compression) && !modes.ContainsKey(cat))
                    modes[cat] = m.unity.compression;
            }
            if (groups.Count == 0)
            {
                EditorUtility.DisplayDialog("SpriteForge", "No SpriteForge sprites found in the project.", "OK");
                return;
            }
            if (!AssetDatabase.IsValidFolder(root)) AssetDatabase.CreateFolder("Assets", "SpriteForgeAtlases");
            var made = new List<string>();
            foreach (var kv in groups)
            {
                string path = $"{root}/{kv.Key}.spriteatlas";
                var atlas = AssetDatabase.LoadAssetAtPath<UnityEngine.U2D.SpriteAtlas>(path);
                bool fresh = atlas == null;
                if (fresh) atlas = new UnityEngine.U2D.SpriteAtlas();
                UnityEditor.U2D.SpriteAtlasExtensions.SetIncludeInBuild(atlas, true);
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
                    maxTextureSize = atlasMax, format = TextureImporterFormat.Automatic,
                });
                modes.TryGetValue(kv.Key, out string mode);
                TextureImporterFormat? fmt = Format(mode, atlasMax);
                if (fmt != null)
                    foreach (string platform in Platforms)
                        UnityEditor.U2D.SpriteAtlasExtensions.SetPlatformSettings(atlas, new TextureImporterPlatformSettings
                        {
                            name = platform, overridden = true, maxTextureSize = atlasMax, format = fmt.Value,
                            textureCompression = TextureImporterCompression.CompressedHQ, compressionQuality = 100,
                        });
                var have = new HashSet<UnityEngine.Object>(UnityEditor.U2D.SpriteAtlasExtensions.GetPackables(atlas));
                UnityEditor.U2D.SpriteAtlasExtensions.Add(atlas, kv.Value.Where(o => o != null && !have.Contains(o)).ToArray());
                if (fresh) AssetDatabase.CreateAsset(atlas, path);
                else EditorUtility.SetDirty(atlas);
                made.Add($"{kv.Key} ({kv.Value.Count})");
            }
            AssetDatabase.SaveAssets();
            Debug.Log($"SpriteForge: game atlases in {root}: {string.Join(", ", made)}" +
                      (skipped > 0 ? $"; {skipped} scrolling layer(s) or sheet(s) over {atlasMax}px left unpacked" : ""));
        }
    }

    internal static class SpriteForgeGameAnimator
    {
        internal static bool Build(AnimatorController ctrl, SFInfo info, Dictionary<string, AnimationClip> clipByTag)
        {
            SFAnimator am = info.doc.meta.animator;
            AnimatorStateMachine sm = ctrl.layers[0].stateMachine;
            var ours = new HashSet<string>(am.states.Select(st => st.name));
            foreach (SFTag t in info.doc.frameTags) ours.Add(t.name); // states of the older one-state-per-clip layout
            ChildAnimatorState foreign = sm.states.FirstOrDefault(cs => !ours.Contains(cs.state.name));
            if (foreign.state != null || sm.stateMachines.Length > 0 || ctrl.layers.Length > 1)
            {
                Debug.Log($"SpriteForge: {ctrl.name} has states or layers of your own; left as is. Delete the controller " +
                          "to get the generated game layout again.");
                return false;
            }

            // the controller is generated output: rebuild it from scratch on every import
            foreach (ChildAnimatorState cs in sm.states.ToArray()) sm.RemoveState(cs.state);
            foreach (AnimatorStateTransition tr in sm.anyStateTransitions.ToArray()) sm.RemoveAnyStateTransition(tr);
            string ctrlPath = AssetDatabase.GetAssetPath(ctrl);
            foreach (BlendTree old in AssetDatabase.LoadAllAssetsAtPath(ctrlPath).OfType<BlendTree>().ToArray())
                UnityEngine.Object.DestroyImmediate(old, true);
            foreach (AnimatorControllerParameter p in ctrl.parameters.ToArray()) ctrl.RemoveParameter(p);

            ctrl.AddParameter("Speed", AnimatorControllerParameterType.Float);
            ctrl.AddParameter("DirX", AnimatorControllerParameterType.Float);
            ctrl.AddParameter("DirY", AnimatorControllerParameterType.Float);
            bool hasDeath = am.states.Any(st => st.role == "death");
            foreach (SFAnimState st in am.states)
            {
                if (string.IsNullOrEmpty(st.param) || ctrl.parameters.Any(p => p.name == st.param)) continue;
                if (st.role == "action") ctrl.AddParameter(st.param, AnimatorControllerParameterType.Trigger);
                else if (st.role == "hold" || st.role == "death") ctrl.AddParameter(st.param, AnimatorControllerParameterType.Bool);
            }
            // face down on top-down / isometric sheets, right on side-view sheets
            AnimatorControllerParameter[] ps = ctrl.parameters;
            foreach (AnimatorControllerParameter p in ps)
            {
                if (p.name == "DirY" && am.directional) p.defaultFloat = -1f;
                if (p.name == "DirX" && !am.directional) p.defaultFloat = 1f;
            }
            ctrl.parameters = ps;

            var states = new Dictionary<string, AnimatorState>();
            int col = 0, row = 0;
            foreach (SFAnimState st in am.states)
            {
                Motion m = MakeMotion(ctrl, st, clipByTag);
                if (m == null) continue;
                int c = st.role == "locomotion" ? 0 : st.role == "action" ? 1 : 2;
                if (c != col) { col = c; row = 0; }
                AnimatorState s = sm.AddState(st.name, new Vector3(260 + 260 * c, 40 + 70 * row++, 0));
                s.motion = m;
                states[st.name] = s;
            }
            if (states.Count == 0) return false;
            AnimatorState def = states.TryGetValue(am.@default ?? "", out AnimatorState d) ? d : states.Values.First();
            sm.defaultState = def;

            // locomotion: each step up the Speed ladder and back down
            List<SFAnimState> loco = am.states.Where(st => st.role == "locomotion" && states.ContainsKey(st.name))
                                              .OrderBy(st => st.speed).ToList();
            for (int i = 0; i + 1 < loco.Count; i++)
            {
                AnimatorState a = states[loco[i].name], b = states[loco[i + 1].name];
                float th = loco[i + 1].speed;
                Instant(a.AddTransition(b)).AddCondition(AnimatorConditionMode.Greater, th, "Speed");
                Instant(b.AddTransition(a)).AddCondition(AnimatorConditionMode.Less, th, "Speed");
            }

            // death first: Any State transitions are checked in order
            foreach (SFAnimState st in am.states.Where(st => st.role == "death" && states.ContainsKey(st.name)))
            {
                AnimatorStateTransition tr = Instant(sm.AddAnyStateTransition(states[st.name]));
                tr.AddCondition(AnimatorConditionMode.If, 0, st.param);
                tr.canTransitionToSelf = false;
                Instant(states[st.name].AddTransition(def)).AddCondition(AnimatorConditionMode.IfNot, 0, st.param);
            }
            foreach (SFAnimState st in am.states.Where(st => (st.role == "action" || st.role == "hold") && states.ContainsKey(st.name)))
            {
                AnimatorState s = states[st.name];
                AnimatorStateTransition tr = Instant(sm.AddAnyStateTransition(s));
                tr.AddCondition(AnimatorConditionMode.If, 0, st.param);
                if (hasDeath) tr.AddCondition(AnimatorConditionMode.IfNot, 0, "Dead");
                if (st.role == "action")
                {
                    tr.canTransitionToSelf = true; // a new trigger restarts the attack (combos, rapid fire)
                    AnimatorStateTransition back = s.AddTransition(def);
                    back.hasExitTime = true;
                    back.exitTime = 1f;
                    back.duration = 0f;
                    back.hasFixedDuration = true;
                }
                else
                {
                    tr.canTransitionToSelf = false;
                    Instant(s.AddTransition(def)).AddCondition(AnimatorConditionMode.IfNot, 0, st.param);
                }
            }
            EditorUtility.SetDirty(ctrl);
            return true;
        }

        static AnimatorStateTransition Instant(AnimatorStateTransition tr)
        {
            tr.hasExitTime = false;
            tr.exitTime = 0f;
            tr.duration = 0f;
            tr.hasFixedDuration = true;
            return tr;
        }

        static Motion MakeMotion(AnimatorController ctrl, SFAnimState st, Dictionary<string, AnimationClip> clipByTag)
        {
            List<SFAnimClip> list = (st.clips ?? new SFAnimClip[0]).Where(c => clipByTag.ContainsKey(c.tag)).ToList();
            if (list.Count == 0) return null;
            if (list.Count == 1) return clipByTag[list[0].tag];
            // one clip per facing; sprite curves are not blended, the closest direction plays
            var bt = new BlendTree
            {
                name = st.name, blendType = BlendTreeType.SimpleDirectional2D,
                blendParameter = "DirX", blendParameterY = "DirY", useAutomaticThresholds = false,
                hideFlags = HideFlags.HideInHierarchy,
            };
            AssetDatabase.AddObjectToAsset(bt, ctrl);
            foreach (SFAnimClip c in list) bt.AddChild(clipByTag[c.tag], new Vector2(c.x, c.y));
            return bt;
        }

        // <prefix>_Character.prefab: SpriteRenderer on the Characters sorting layer, the generated Animator and
        // SpriteForgeCharacter. Regenerated on every import: make a Prefab Variant for your own changes.
        internal static void BuildCharacterPrefab(SFInfo info, string animDir, AnimatorController ctrl,
                                                  Dictionary<string, Sprite> sprites)
        {
            SFAnimator am = info.doc.meta.animator;
            var go = new GameObject(info.prefix);
            try
            {
                var sr = go.AddComponent<SpriteRenderer>();
                SFAnimState first = am.states.FirstOrDefault(st => st.name == am.@default) ?? am.states[0];
                string firstTag = first.clips != null && first.clips.Length > 0 ? first.clips[0].tag : null;
                SFTag tag = info.doc.frameTags.FirstOrDefault(t => t.name == firstTag) ?? info.doc.frameTags[0];
                if (sprites.TryGetValue(info.doc.frames[tag.from].filename, out Sprite sp)) sr.sprite = sp;
                if (SpriteForgeVfxPrefab.HasSortingLayer("Characters")) sr.sortingLayerName = "Characters";
                go.AddComponent<Animator>().runtimeAnimatorController = ctrl;

                Type t = Type.GetType("SpriteForge.SpriteForgeCharacter, Assembly-CSharp");
                if (t != null)
                {
                    var so = new SerializedObject(go.AddComponent(t));
                    so.FindProperty("flipWithDirection").boolValue = am.flip_x;
                    so.FindProperty("directional").boolValue = am.directional;
                    so.ApplyModifiedPropertiesWithoutUndo();
                }
                else Debug.LogWarning("SpriteForge: SpriteForgeCharacter not found; run install-unity again to copy Runtime/ " +
                                      "(without it the clips' gameplay events have no receiver).");
                SpriteForgeHitboxPrefab.Add(go, info);
                PrefabUtility.SaveAsPrefabAsset(go, $"{animDir}/{info.prefix}_Character.prefab");
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(go);
            }
        }
    }

    // Lit 2D: the normal map becomes the sprites' _NormalMap secondary texture, which URP's Sprite-Lit material
    // and 2D lights use. The normal map may import after its sheet; then the sheet is imported again once.
    internal static class SpriteForgeNormalMaps
    {
        static readonly HashSet<string> waiting = new HashSet<string>();

        internal static void Assign(ISpriteEditorDataProvider dp, string sheetPath)
        {
            string normalPath = sheetPath.Substring(0, sheetPath.Length - 4) + "_normal.png";
            var secondary = dp.GetDataProvider<ISecondaryTextureDataProvider>();
            if (secondary == null) return;
            var keep = (secondary.textures ?? new SecondarySpriteTexture[0]).Where(t => t.name != "_NormalMap").ToList();
            if (File.Exists(normalPath))
            {
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(normalPath);
                if (tex == null)
                {
                    waiting.Add(sheetPath); // not imported yet: retry after it is
                    secondary.textures = keep.ToArray();
                    return;
                }
                keep.Add(new SecondarySpriteTexture { name = "_NormalMap", texture = tex });
            }
            secondary.textures = keep.ToArray();
        }

        internal static void AfterImport(string[] imported)
        {
            foreach (string p in imported)
            {
                string sheet = SpriteForgePostprocessor.NormalMapBase(p);
                if (sheet == null || !waiting.Remove(sheet)) continue;
                EditorApplication.delayCall += () => AssetDatabase.ImportAsset(sheet, ImportAssetOptions.ForceUpdate);
            }
        }
    }

    // Hurtbox and hitboxes from the sheet JSON (frames[].hurtbox / hitbox, cell pixels, top-left origin):
    // a BoxCollider2D that follows the body and SpriteForgeHitboxes, which checks the attack area on the
    // strike frames and raises onHit once per target per swing.
    internal static class SpriteForgeHitboxPrefab
    {
        internal static void Add(GameObject go, SFInfo info)
        {
            SFFrame[] frames = info.doc.frames;
            if (frames == null || !frames.Any(f => f.hurtbox != null && f.hurtbox.Length == 4)) return;
            Type t = Type.GetType("SpriteForge.SpriteForgeHitboxes, Assembly-CSharp");
            if (t == null)
            {
                Debug.LogWarning("SpriteForge: SpriteForgeHitboxes not found; run install-unity again to copy Runtime/.");
                return;
            }
            var body = go.AddComponent<BoxCollider2D>();
            var so = new SerializedObject(go.AddComponent(t));
            so.FindProperty("body").objectReferenceValue = body;
            SerializedProperty names = so.FindProperty("frameNames");
            SerializedProperty hurt = so.FindProperty("hurtboxes");
            SerializedProperty hit = so.FindProperty("hitboxes");
            names.arraySize = hurt.arraySize = hit.arraySize = frames.Length;
            for (int i = 0; i < frames.Length; i++)
            {
                names.GetArrayElementAtIndex(i).stringValue = frames[i].filename;
                hurt.GetArrayElementAtIndex(i).rectValue = ToRect(frames[i].hurtbox);
                hit.GetArrayElementAtIndex(i).rectValue = ToRect(frames[i].hitbox);
            }
            so.ApplyModifiedPropertiesWithoutUndo();
        }

        static Rect ToRect(int[] b) => b != null && b.Length == 4 ? new Rect(b[0], b[1], b[2], b[3]) : Rect.zero;
    }

    // A ready-to-spawn prefab for each VFX spec: SpriteRenderer (+ additive material), Animator, sorting
    // layer and the SpriteForgeVFX player (found by name so the importer also compiles without Runtime/).
    internal static class SpriteForgeVfxPrefab
    {
        internal const string AdditiveMatPath = "Assets/SpriteForge/SpriteForge_Additive.mat";

        internal static Material AdditiveMaterial()
        {
            var mat = AssetDatabase.LoadAssetAtPath<Material>(AdditiveMatPath);
            if (mat != null) return mat;
            Shader sh = Shader.Find("SpriteForge/Additive");
            if (sh == null)
            {
                Debug.LogWarning("SpriteForge: shader 'SpriteForge/Additive' not found; run install-unity again to copy Shaders/.");
                return null;
            }
            if (!AssetDatabase.IsValidFolder("Assets/SpriteForge")) AssetDatabase.CreateFolder("Assets", "SpriteForge");
            mat = new Material(sh) { name = "SpriteForge_Additive" };
            AssetDatabase.CreateAsset(mat, AdditiveMatPath);
            return mat;
        }

        internal static bool HasSortingLayer(string name) => SortingLayer.layers.Any(l => l.name == name);

        internal static void Build(SFInfo info, string animDir, AnimatorController ctrl, List<AnimationClip> clips,
                                   Dictionary<string, Sprite> sprites)
        {
            SFVfx vfx = info.doc.meta.vfx;
            AnimationClip firstClip = clips[0];
            // magic sheets: one row (or one intro/loop/end set) per element; the prefab starts on the first element
            string element = vfx.elements != null && vfx.elements.Length > 0 ? vfx.elements[0] : "";
            string endPhase = string.IsNullOrEmpty(vfx.end_phase) ? "end" : vfx.end_phase;
            AnimationClip endClip = clips.FirstOrDefault(c => c.name == $"{info.prefix}_{element}_{endPhase}");
            bool additive = vfx.blend == "additive";
            bool back = vfx.layer == "back";
            SFTag tag = info.doc.frameTags.FirstOrDefault(t => $"{info.prefix}_{t.name}" == firstClip.name)
                        ?? info.doc.frameTags[0];

            var go = new GameObject(info.prefix + "_VFX");
            try
            {
                var sr = go.AddComponent<SpriteRenderer>();
                if (sprites.TryGetValue(info.doc.frames[tag.from].filename, out Sprite first)) sr.sprite = first;
                if (additive)
                {
                    Material m = AdditiveMaterial();
                    if (m != null) sr.sharedMaterial = m;
                }
                string layerName = back ? "GroundFX" : "VFX";
                if (HasSortingLayer(layerName)) sr.sortingLayerName = layerName;
                else sr.sortingOrder = back ? -10 : 10; // dust/shadows under characters, impacts over them

                go.AddComponent<Animator>().runtimeAnimatorController = ctrl;

                Type player = Type.GetType("SpriteForge.SpriteForgeVFX, Assembly-CSharp");
                if (player != null)
                {
                    var comp = go.AddComponent(player);
                    var so = new SerializedObject(comp);
                    so.FindProperty("duration").floatValue = firstClip.length;
                    // a phased spell lives until End() is called; one-shots remove themselves when done
                    so.FindProperty("onEnd").enumValueIndex = tag.loop || vfx.phased ? 2 : 0; // Loop : Destroy
                    SerializedProperty p;
                    if ((p = so.FindProperty("element")) != null) p.stringValue = element;
                    if ((p = so.FindProperty("phased")) != null) p.boolValue = vfx.phased;
                    if ((p = so.FindProperty("endPhase")) != null) p.stringValue = endPhase;
                    if ((p = so.FindProperty("endDuration")) != null) p.floatValue = endClip != null ? endClip.length : 0.4f;
                    if (vfx.phased && (p = so.FindProperty("randomFlipX")) != null) p.boolValue = false; // projectiles point right
                    so.ApplyModifiedPropertiesWithoutUndo();
                }
                string path = $"{animDir}/{info.prefix}_VFX.prefab";
                PrefabUtility.SaveAsPrefabAsset(go, path);
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(go);
            }
        }
    }

    // A parallax layer prefab for each background spec: SpriteRenderer (Tiled 3x wide for seamless layers so
    // it never runs out while the camera moves), Background/Foreground sorting by depth, an Animator for
    // ambient loops, and SpriteForgeParallax (pixel-snapped parallax + optional auto-scroll).
    internal static class SpriteForgeBackgroundPrefab
    {
        internal static void Build(SFInfo info, string dir, AnimatorController ctrl, Dictionary<string, Sprite> sprites)
        {
            SFBackground bg = info.doc.meta.background;
            bool front = bg.role == "foreground" || bg.depth < 0;
            bool tiled = bg.seamless && bg.role != "prop";
            var go = new GameObject(info.prefix + "_BG");
            try
            {
                var sr = go.AddComponent<SpriteRenderer>();
                SFTag tag = info.doc.frameTags[0];
                if (sprites.TryGetValue(info.doc.frames[tag.from].filename, out Sprite first)) sr.sprite = first;
                if (tiled && sr.sprite != null)
                {
                    sr.drawMode = SpriteDrawMode.Tiled;
                    sr.tileMode = SpriteTileMode.Continuous;
                    Vector2 sz = sr.sprite.rect.size / sr.sprite.pixelsPerUnit;
                    sr.size = new Vector2(sz.x * 3f, sz.y);
                }
                string layer = front ? "Foreground" : "Background";
                if (SpriteForgeVfxPrefab.HasSortingLayer(layer)) sr.sortingLayerName = layer;
                // farther layers draw first; without the sorting layers use a low/high order instead
                int order = Mathf.RoundToInt(-bg.depth * 100f);
                sr.sortingOrder = SpriteForgeVfxPrefab.HasSortingLayer(layer) ? order : (front ? 1000 : -1000) + order;
                if (ctrl != null) go.AddComponent<Animator>().runtimeAnimatorController = ctrl;

                Type comp = Type.GetType("SpriteForge.SpriteForgeParallax, Assembly-CSharp");
                if (comp != null)
                {
                    var so = new SerializedObject(go.AddComponent(comp));
                    so.FindProperty("parallax").floatValue = bg.depth;
                    so.FindProperty("autoScrollPxPerSec").floatValue = bg.scroll;
                    so.FindProperty("pixelsPerUnit").floatValue = info.Ppu;
                    so.FindProperty("repeatX").boolValue = tiled;
                    so.ApplyModifiedPropertiesWithoutUndo();
                }
                PrefabUtility.SaveAsPrefabAsset(go, $"{dir}/{info.prefix}_BG.prefab");
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(go);
            }
        }
    }

    internal static class SpriteForgeMenu
    {
        // ---------- Characters
        [MenuItem("Tools/SpriteForge/Characters/Add Layer Sheet To Selected Character...")]
        static void AddLayer()
        {
            GameObject bodyGo = Selection.activeGameObject;
            SpriteRenderer body = bodyGo != null ? bodyGo.GetComponent<SpriteRenderer>() : null;
            if (body == null)
            {
                EditorUtility.DisplayDialog("SpriteForge", "Select the character's GameObject (with its SpriteRenderer) in the scene first.", "OK");
                return;
            }
            string abs = EditorUtility.OpenFilePanel("SpriteForge layer sheet (<name>_<layer>_sheet.png)", Application.dataPath, "png");
            if (string.IsNullOrEmpty(abs)) return;
            string path = "Assets" + abs.Replace('\\', '/').Substring(Application.dataPath.Length);
            SFInfo info = SpriteForgePostprocessor.Identify(path);
            if (info == null || string.IsNullOrEmpty(info.doc.meta.layer_of))
            {
                EditorUtility.DisplayDialog("SpriteForge", "That is not a SpriteForge layer sheet (render a spec with \"layers\").", "OK");
                return;
            }
            Sprite[] sprites = AssetDatabase.LoadAllAssetRepresentationsAtPath(path).OfType<Sprite>().ToArray();
            var go = new GameObject(info.doc.meta.layer);
            Undo.RegisterCreatedObjectUndo(go, "SpriteForge layer");
            go.transform.SetParent(bodyGo.transform, false);
            go.AddComponent<SpriteRenderer>();
            Type t = Type.GetType("SpriteForge.SpriteForgeEquipment, Assembly-CSharp");
            if (t == null)
            {
                Debug.LogWarning("SpriteForge: SpriteForgeEquipment not found; run install-unity again to copy Runtime/.");
                return;
            }
            var so = new SerializedObject(go.AddComponent(t));
            so.FindProperty("body").objectReferenceValue = body;
            so.FindProperty("bodyPrefix").stringValue = info.doc.meta.layer_of;
            so.FindProperty("layerPrefix").stringValue = info.prefix;
            so.FindProperty("orderOffset").intValue = info.doc.meta.layer == "shadow" ? -1 : 1;
            SerializedProperty arr = so.FindProperty("sprites");
            arr.arraySize = sprites.Length;
            for (int i = 0; i < sprites.Length; i++) arr.GetArrayElementAtIndex(i).objectReferenceValue = sprites[i];
            so.ApplyModifiedProperties();
            Selection.activeGameObject = go;
            Debug.Log($"SpriteForge: '{info.doc.meta.layer}' now follows {bodyGo.name}'s frames. Swap gear at runtime with " +
                      "SpriteForgeEquipment.SetSprites(otherSheetSprites).");
        }

        // ---------- Backgrounds
        const string PpcMenu = "Tools/SpriteForge/Backgrounds/Setup Pixel Perfect Camera/";
        [MenuItem(PpcMenu + "256x144")] static void P256() => SetupPixelPerfectCamera(256, 144);
        [MenuItem(PpcMenu + "320x180")] static void P320() => SetupPixelPerfectCamera(320, 180);
        [MenuItem(PpcMenu + "384x216")] static void P384() => SetupPixelPerfectCamera(384, 216);
        [MenuItem(PpcMenu + "480x270")] static void P480() => SetupPixelPerfectCamera(480, 270);
        [MenuItem(PpcMenu + "640x360")] static void P640() => SetupPixelPerfectCamera(640, 360);

        // Pixel Perfect Camera snaps the camera and sprites to the pixel grid: no seams between tiles, no
        // jitter on parallax layers. Uses the URP component when URP is installed, else the 2D package one.
        static void SetupPixelPerfectCamera(int w, int h)
        {
            Camera cam = Camera.main;
            if (cam == null)
            {
                EditorUtility.DisplayDialog("SpriteForge", "No camera tagged MainCamera in the open scene.", "OK");
                return;
            }
            Type t = Type.GetType("UnityEngine.Rendering.Universal.PixelPerfectCamera, Unity.RenderPipelines.Universal.Runtime")
                     ?? Type.GetType("UnityEngine.U2D.PixelPerfectCamera, Unity.2D.PixelPerfect");
            if (t == null)
            {
                EditorUtility.DisplayDialog("SpriteForge", "Pixel Perfect Camera not found. Install URP (2D Renderer) or the " +
                                            "'2D Pixel Perfect' package from the Package Manager.", "OK");
                return;
            }
            int ppu = 16;
            Sprite sel = Selection.activeObject as Sprite;
            if (sel == null && Selection.activeObject != null)
                sel = AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GetAssetPath(Selection.activeObject)).OfType<Sprite>().FirstOrDefault();
            if (sel != null) ppu = Mathf.RoundToInt(sel.pixelsPerUnit);
            Component ppc = cam.GetComponent(t);
            if (ppc == null) ppc = Undo.AddComponent(cam.gameObject, t);
            Undo.RecordObject(ppc, "SpriteForge pixel perfect camera");
            t.GetProperty("assetsPPU")?.SetValue(ppc, ppu);
            t.GetProperty("refResolutionX")?.SetValue(ppc, w);
            t.GetProperty("refResolutionY")?.SetValue(ppc, h);
            EditorUtility.SetDirty(ppc);
            Debug.Log($"SpriteForge: Pixel Perfect Camera {w}x{h} @ {ppu} PPU (select a sprite first to use its PPU). " +
                      "Also pack tiles into a Sprite Atlas with 2 px padding (Tools > SpriteForge > Create Sprite Atlas) " +
                      "to stop 1 px seams between tiles.");
        }

        [MenuItem("Tools/SpriteForge/Backgrounds/Create Ambient Particles From Selected Sprite")]
        static void CreateAmbient()
        {
            Sprite sprite = Selection.activeObject as Sprite;
            if (sprite == null && Selection.activeObject != null)
                sprite = AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GetAssetPath(Selection.activeObject))
                                      .OfType<Sprite>().FirstOrDefault();
            if (sprite == null)
            {
                EditorUtility.DisplayDialog("SpriteForge", "Select a small sprite (firefly, leaf, dust mote, snowflake) in the Project window.", "OK");
                return;
            }
            var go = new GameObject("AmbientParticles");
            Undo.RegisterCreatedObjectUndo(go, "SpriteForge ambient particles");
            Camera cam = Camera.main;
            if (cam != null) go.transform.SetParent(cam.transform, false); // covers the screen wherever the camera goes
            go.transform.localPosition = new Vector3(0, 0, 10);
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.loop = true;
            main.prewarm = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(4f, 8f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.05f, 0.25f);
            main.startSize = sprite.rect.width / sprite.pixelsPerUnit;
            main.maxParticles = 40;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission;
            em.rateOverTime = 4f;
            var shape = ps.shape;
            shape.shapeType = ParticleSystemShapeType.Box;
            float hh = cam != null && cam.orthographic ? cam.orthographicSize : 5f;
            float hw = hh * (cam != null ? cam.aspect : 16f / 9f);
            shape.scale = new Vector3(hw * 2.2f, hh * 2.2f, 0.1f);
            var noise = ps.noise;
            noise.enabled = true;
            noise.strength = 0.15f;
            noise.frequency = 0.3f;
            noise.scrollSpeed = 0.1f;
            var sheet = ps.textureSheetAnimation;
            sheet.enabled = true;
            sheet.mode = ParticleSystemAnimationMode.Sprites;
            sheet.AddSprite(sprite);
            var r = go.GetComponent<ParticleSystemRenderer>();
            if (SpriteForgeVfxPrefab.HasSortingLayer("Foreground")) r.sortingLayerName = "Foreground";
            Selection.activeGameObject = go;
            Debug.Log("SpriteForge: created AmbientParticles (slow drifting sprites over the whole view). Use the additive " +
                      "material for fireflies; set gravity ~0.05 for falling leaves.");
        }

        // ---------- VFX
        [MenuItem("Tools/SpriteForge/Create Sorting Layers (Background, GroundFX, Characters, VFX, Foreground)")]
        static void CreateSortingLayers()
        {
            var tagManager = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            SerializedProperty layers = tagManager.FindProperty("m_SortingLayers");
            string[] wanted = { "Background", "GroundFX", "Characters", "VFX", "Foreground" }; // back -> front
            int Find(string n)
            {
                for (int i = 0; i < layers.arraySize; i++)
                    if (layers.GetArrayElementAtIndex(i).FindPropertyRelative("name").stringValue == n) return i;
                return -1;
            }
            int added = 0;
            for (int w = 0; w < wanted.Length; w++)
            {
                if (Find(wanted[w]) >= 0) continue;
                // insert right after the previous wanted layer (or before the next one) to keep the order
                int at = layers.arraySize;
                int prev = w > 0 ? Find(wanted[w - 1]) : -1;
                if (prev >= 0) at = prev + 1;
                else
                    for (int k = w + 1; k < wanted.Length; k++)
                        if (Find(wanted[k]) >= 0) { at = Find(wanted[k]); break; }
                layers.InsertArrayElementAtIndex(Mathf.Min(at, layers.arraySize));
                SerializedProperty e = layers.GetArrayElementAtIndex(Mathf.Min(at, layers.arraySize - 1));
                e.FindPropertyRelative("name").stringValue = wanted[w];
                e.FindPropertyRelative("uniqueID").intValue = (int)(UnityEngine.Random.value * int.MaxValue) + 1;
                added++;
            }
            tagManager.ApplyModifiedProperties();
            Debug.Log($"SpriteForge: added {added} sorting layer(s). Background: parallax layers (far to near by order); " +
                      "GroundFX: dust and shadows under characters; Characters; VFX: impacts and explosions; " +
                      "Foreground: silhouettes in front. Reimport VFX/backgrounds to update their prefabs.");
        }

        [MenuItem("Tools/SpriteForge/VFX/Create Pixel Spark Particles From Selected Sprite")]
        static void CreateSparks()
        {
            Sprite sprite = Selection.activeObject as Sprite;
            if (sprite == null && Selection.activeObject != null)
                sprite = AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GetAssetPath(Selection.activeObject))
                                      .OfType<Sprite>().FirstOrDefault();
            if (sprite == null)
            {
                EditorUtility.DisplayDialog("SpriteForge", "Select a small spark sprite (1x1 to 3x3 px, e.g. from vfx_particles) in the Project window.", "OK");
                return;
            }
            var go = new GameObject("PixelSparks");
            Undo.RegisterCreatedObjectUndo(go, "SpriteForge sparks");
            var ps = go.AddComponent<ParticleSystem>();
            ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = ps.main;
            main.duration = 0.3f;
            main.loop = false;
            main.startLifetime = new ParticleSystem.MinMaxCurve(0.2f, 0.45f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(2f, 5f);
            main.startSize = sprite.rect.width / sprite.pixelsPerUnit; // exactly the sprite's pixel size
            main.gravityModifier = 1.2f;
            main.maxParticles = 64;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            var em = ps.emission;
            em.rateOverTime = 0f;
            em.SetBursts(new[] { new ParticleSystem.Burst(0f, 10, 16) });
            var shape = ps.shape;
            shape.shapeType = ParticleSystemShapeType.Circle;
            shape.radius = 0.05f;
            var sheet = ps.textureSheetAnimation;
            sheet.enabled = true;
            sheet.mode = ParticleSystemAnimationMode.Sprites;
            sheet.AddSprite(sprite);
            var r = go.GetComponent<ParticleSystemRenderer>();
            Material add = SpriteForgeVfxPrefab.AdditiveMaterial();
            if (add != null) r.sharedMaterial = add;
            if (SpriteForgeVfxPrefab.HasSortingLayer("VFX")) r.sortingLayerName = "VFX";
            Selection.activeGameObject = go;
            Debug.Log("SpriteForge: created PixelSparks (burst of 10-16 pixel sparks, additive, no size/colour fades). " +
                      "Make it a child of a VFX prefab so SpriteForgeVFX plays it on spawn.");
        }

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
