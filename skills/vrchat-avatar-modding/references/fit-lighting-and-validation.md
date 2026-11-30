# Local Fit, Textures, Lighting, And Isolated Validation

## Texture Editing And Precise Position Offsets

- **Textures, PSDs, decals, and UV recolors** follow the [PSD-first UV texture workflow](psd-texture-workflow.md).
- **Precise position offsets**: Record original and current values separately. Unity world up is `+Y`, while Inspector `localPosition` is in the parent's coordinate frame. Distinguish absolute offset from original vs. incremental delta from current, and convert units explicitly (in meter-scale Unity scenes, `0.005` = 5 mm). For skinned accessories, moving only the renderer Transform may not move visible geometry—locate a dedicated weighted bone chain or adjust the cloned work mesh instead, verifying no shared bone weights are affected.

## Local Fit Without Silently Shrinking The Body

For full cross-avatar retargeting of outfits built for a different base avatar (donor selection, skeleton joint-warp retargeting, BlendShape/collider/constraint remapping, and radial slice refitting), see [cross-avatar-clothing-fitting.md](cross-avatar-clothing-fitting.md).

Identify the exact intersecting surfaces and pose from a reproducible render or marked screenshot before editing. Hair through a collar, skin through a short sleeve, and skirt through a leg require different fixes.

- An oversized opening/gap calls for a **garment silhouette** edit; deformation around the wrong joint points to **weights/bind poses**; secondary-motion clipping may need **PhysBone limits/colliders** (do not treat colliders as a universal cloth solver).
- Respect requests to preserve body silhouette: never silently substitute shrinking, deleting, masking, or hiding body geometry when asked to fit the garment. Audit pre-existing MA/FX body-shrink rules separately from new edits.
- **Footwear/sole clipping from body-posture BlendShapes**: Before stretching a flat sock or shoe mesh over a heeled/pointed-foot default body, inspect active body foot-posture BlendShapes. When the mismatch is postural, prefer a garment-scoped `ModularAvatarShapeChanger` using `ShapeChangeType.Set` (never `Delete`) to reset foot-posture shapes and apply subtle vendor foot/toe shrink shapes strictly while the footwear and outfit are active (`0` extra synced bits, automatic restoration when bare or switching outfits), verified via NDMF baked `MA Responsive` layers, zero-protrusion sole clearance, and upward sole + front/side cuff renders.
- For small local cuff/hem tightening, select a verified local region in the current arm/garment coordinate frame with smooth falloff into the untouched shell, preserving seam thickness, lining, and buttons. Use measured clearance rather than hardcoded world coordinates copied from another avatar.
- World-space vertex edits on a skinned mesh must transform through the **weighted skin matrix**, not merely `renderer.worldToLocalMatrix`, unless pose/bind equivalence is verified.
- Always clone the original accepted mesh for each candidate rather than repeatedly deforming a failed output. Preserve vertex order, UVs, submeshes, material slots, bone weights, bind poses, and blendshapes.
- **Never overwrite an existing `.asset` mesh with `EditorUtility.CopySerialized`**: Unity's GPU VBO cache can desync from serialized vertices and bounds. Always `Instantiate`, edit, call `RecalculateBounds()` and `UploadMeshData(false)`, save via `AssetDatabase.CreateAsset` to a new versioned work asset, and reassign `sharedMesh`.
- **Prefer directional sector trims over global radial pushes**: When only one angular/height zone clips (e.g., the rear lower hem of an inner skirt poking through an outer coat), apply a smooth azimuth- and height-gated trim solely to that offending zone so approved front and side silhouettes keep exact `0.000 mm` delta instead of inflating the coat or creating a waist crease.
- **Rule out native garment details before editing**: Before pushing or removing tiny symmetric dark or metallic marks (e.g., rear double-vent shadows or `Submesh[1]` decorative rivets), check source FBX submesh material slots and rest geometry to confirm they are actual clipping rather than intentional outfit details.
- **Balance garment PhysBones before adding `Hips` colliders**: Oversized `Hips` colliders often balloon or skew front coat panels; tune per-chain PhysBone `radius` and `pull` together with minimal local clearance and test both idle and walking/motion poses.
- Re-test normal, lowered, forward, raised, and bent arms plus sleeve/layer toggles; tightening reduces a gap but can introduce new penetration during motion. Major torso/silhouette rebuilds belong in `vrchat-clothing-rebuild` (Blender).
- If the user rejects a body-shrink correction, remove **both** its mesh/blendshape contribution and every controller or Modular Avatar rule that activates it; a default weight of `0` is insufficient if an animation drives it back to `100`.

## Lighting Mismatch Is Not Automatically Emission

Compare accepted reference materials and affected renderers under identical conditions:

1. Shader variant, base textures/tints, enabled emission layers/strength, unlit contribution, minimum/maximum light clamps, monochrome lighting, shadow/environment settings, and optional light-reactive plugins.
2. Probe usage and **resolved** `probeAnchor` transforms after MA/NDMF build. A null source anchor may inherit correctly via `MA Mesh Settings`, whereas a non-null anchor can silently point to an imported source prefab's stale bone instead of the current avatar's Chest.
3. Renderer bounds, `rootBone`, and vertex/additional-light behaviour.

A higher minimum-light floor can make an outfit look emissive in dark worlds even with emission disabled. Match against an approved reference material on the same avatar rather than hardcoding a universal numeric floor. Test dark, neutral, bright, and colored-light conditions.

`VrcAvatarIntegration.CloneMaterialLighting` copies only an explicit float-property allowlist into a **new** work material while preserving textures and tints. Update any material-swap animations referencing that renderer slot as well.

## Isolated Validation Without Polluting The Work Scene

- **Never pollute the work scene's rest skeleton**: Perform animation sampling, hip shifts, and bent-arm/crouch checks exclusively on a temporary clone or disposable preview scene—never sample animations directly onto the saved work scene's source avatar, which can bake pose offsets into the rest skeleton and cause NDMF-merged outfits to float/offset.
- Respect requests not to enter Play Mode, overwrite the active avatar with a baked clone, or switch the user's Scene View from `Persp` to `Ortho`.
- Wrap offscreen checks in `try/finally` to restore active scene, selection, camera state, and lighting. Destroy only owned clones and temporary objects.
- On supported NDMF versions, use `OverrideTemporaryDirectoryScope(null)` so diagnostic bake assets remain transient without clearing unrelated previews.
- **Prove poses actually changed**: Multiple manual poses rendered inside one editor callback can display stale skinned matrices. Verify geometry changed between poses; if needed, `BakeMesh` each posed renderer to transient static renderers, capture, and restore. Identical images with different filenames are not proof.
  - **Parent-scale pitfall with `BakeMesh(mesh, true)`**: `BakeMesh(mesh, true)` already includes scale. Multiplying baked vertices by `smr.transform.localToWorldMatrix` double-scales renderers under non-unit parents; transform to world space with `Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one)`.
  - **Eliminate same-frame GPU skinning lag in offscreen `cam.Render()`**: Evaluating a `PlayableGraph` and calling `cam.Render()` in the same callback can draw stale GPU skin matrices from the previous frame even when `Transform.localScale` and `BakeMesh` changed. Set `smr.forceMatrixRecalculationPerRender = true` on active skinned renderers before `cam.Render()`, and set `cam.targetTexture = null` before `UnityEngine.Object.DestroyImmediate(rt)` to avoid console errors.
  - **VRChat-faithful `PlayableGraph` and Play-Mode PhysBone timing**: Never assign built FX directly to a Humanoid `Animator.runtimeAnimatorController` (collapses humanoid muscles downward, e.g., `headY ~ 0.19 m`) or call `anim.Rebind()` (resets `LightController` materials to black silhouettes). Use `GestureManager` (`ModuleVrc3`) or a 2-layer `PlayableGraph` (`Base` = built Locomotion + `FX` = built FX masked with an all-false Humanoid `AvatarMask`) with neutral lighting (`LightController/LightLimit = 0.5f, Blend = 0f`). For settled Play-Mode PhysBone renders, enable `Application.runInBackground = true` if unfocused and wait until `Time.time > 2.0f`.
- Frame cameras from measured avatar bones/bounds, not assumed world coordinates. Report source checks, baked clone checks, reached Animator transitions, pose renders, and VRChat in-game checks separately.

## Running The Integration Utility Self-Test

Copy `scripts/VrcAvatarIntegration.cs` and `scripts/VrcAvatarIntegrationSelfTest.cs` into a uniquely named work `Editor` folder, wait for compilation, and call:

```csharp
VrcAvatarIntegrationSelfTest.Run("Assets/VRCWork/<unique-empty-test-folder>");
```

The harness tests visibility curve cloning, nested/BlendTree controller patching, float-only material lighting copies, overwrite guardrails, and rest-pose-invariant skin rebinding on synthetic data (saving only its own test assets via `SaveAssetIfDirty`). Delete only that owned test folder after reviewing the result.
