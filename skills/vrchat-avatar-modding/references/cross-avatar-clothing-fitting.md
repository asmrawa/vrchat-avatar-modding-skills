# Cross-Avatar Clothing Adaptation In Unity

Use this pure-Unity, non-destructive workflow when adapting an outfit authored for a **donor base avatar** onto a **target VRChat avatar** that lacks a native vendor variant. It preserves UV islands, submeshes, material slots, bone weights, and BlendShapes without altering vendor FBX or prefab assets.

- If the vendor already ships an adapted prefab matching the target avatar's rig and proportions, use standard Modular Avatar installation in `SKILL.md` and [wardrobe-and-shared-accessories.md](wardrobe-and-shared-accessories.md).
- For experimental Blender torso reconstruction (only when explicitly requested after project backup), see `vrchat-clothing-rebuild`.

## Pre-Flight: Donor Variant Selection And Part Reuse

1. **Pick the closest donor variant first**: When an outfit package includes variants for multiple base avatars, measure torso height (`Distance(Hips, Neck)`), shoulder width, chest fullness, and limb/foot proportions against the target avatar before writing any fitting code. Starting from the closest silhouette dramatically cuts warp distortion at sleeves, collars, and hems.
2. **Evaluate native or existing part reuse**: Before deforming mismatched donor footwear or innerwear across radically different ankle/foot proportions, check whether compatible socks, shoes, shorts, or underlayers already fitted to the target avatar can be reused and material-matched cleanly.
3. **Isolate the workspace**: Create a versioned work scene and work folder (`Assets/VRCWork/<Avatar>/<vNN_Topic>/` with `Meshes/`, `Materials/`, `Animations/`, `Editor/`). Instantiate the chosen donor outfit prefab under the target avatar root and unpack **only** the outfit instance—never unpack the target avatar or edit vendor source assets.

## Stage 1: Skeleton-Guided Joint Warp Retargeting

Run a deterministic Editor pass over the unpacked outfit clone in rest pose:

1. **Freeze constraints**: Record the original `enabled` state of every `VRCConstraintBase` on the outfit and disable them before moving or scaling any bone.
2. **Map canonical `HumanBodyBones` and align root proportions**:
   - Pair donor armature bones to target `Animator.GetBoneTransform(...)` across `Hips`, `Spine`, `Chest`, `Neck`, `Head`, and bilateral `Shoulder`, `UpperArm`, `LowerArm`, `Hand`, `UpperLeg`, `LowerLeg`, `Foot`, and `Toes`.
   - Scale the outfit uniformly from the measured torso ratio (`Distance(targetHips, targetNeck) / Distance(donorHips, donorNeck)`, blended slightly toward shoulder/chest ratio if needed) and translate the outfit root so `donorHips` aligns with `targetHips`.
3. **Compute per-joint warp matrices (`warp[bone]`)**:
   - For each mapped bone (`from -> to`), build:
     `warp[from] = Matrix4x4.TRS(to.position, rot, Vector3.one) * Matrix4x4.Translate(-from.position)`
   - For limb segments (`UpperArm`, `LowerArm`, `UpperLeg`, `LowerLeg`, `Foot`), set `rot = Quaternion.FromToRotation((donorChild - donorBone).normalized, (targetChild - targetBone).normalized)` so A-pose vs. T-pose limb angles align cleanly.
   - Walk unmapped private cloth-bone subtrees top-down so each unmapped bone inherits its nearest mapped ancestor's warp (`warp[t] = warp[t.parent]`).
4. **Warp skinned vertices, normals, tangents, AND BlendShape deltas**:
   - For each outfit `SkinnedMeshRenderer`, compute per-bone local warp:
     `skin[i] = smr.transform.worldToLocalMatrix * warp[bones[i]] * bones[i].localToWorldMatrix * bindposes[i]`
   - Blend each vertex's matrix `M_v` using `mesh.GetAllBoneWeights()` and `mesh.GetBonesPerVertex()`.
   - Transform `vertices` (`MultiplyPoint3x4`), `normals` (`MultiplyVector` + normalize), and `tangents` (`MultiplyVector` + normalize, keeping handedness `w`).
   - **Always transform BlendShape frame deltas too**: Read every frame via `GetBlendShapeFrameVertices`, multiply `deltaVertices`, `deltaNormals`, and `deltaTangents` by `M_v.MultiplyVector(...)`, and rebuild frames with `ClearBlendShapes()` + `AddBlendShapeFrame(...)`. Skipping BlendShape warping breaks vendor layering and shrink shapes (`For_Coat`, `For_Blazer`, bust/chest shapes).
5. **Reparent private cloth chains and remap serialized references**:
   - Move each private cloth-only bone subtree root under its mapped target parent (`branch.SetParent(remap[branch.parent], true)`), placing it at `warp[branch].MultiplyPoint3x4(branch.position)` with its warped rotation.
   - Destroy donor-avatar-specific Modular Avatar components (`ModularAvatarMergeArmature`, `ModularAvatarOutfitRoot`, `ModularAvatarMeshSettings`, `ModularAvatarBlendshapeSync`, `ModularAvatarShapeChanger`, `ModularAvatarObjectToggle`) targeting the donor's rig or body.
   - Inspect every remaining `MonoBehaviour` (`VRCPhysBone`, constraints, helpers) via `SerializedObject` and remap every `ObjectReference` pointing to a donor `Transform` in `remap` to its paired target bone.
6. **Transform `VRCPhysBoneCollider` frames and re-bake `VRCConstraintBase`**:
   - For each `VRCPhysBoneCollider` whose `rootTransform` remaps from `old` to `next`, project its local `position` and `rotation` through `warp[old]` into `next`'s local space, and scale `height` and `radius` by `old.lossyScale.y / next.lossyScale.y`.
   - Call `TryBakeCurrentOffsets(VRCConstraintBase.BakeOptions.BakeAll)` on each `VRCConstraintBase`, restore original `enabled` flags, and call `ApplyConfigurationChanges()`.
7. **Recompute bind poses and save versioned `.asset` meshes**:
   - Set `fit.bindposes[i] = newBones[i].worldToLocalMatrix * smr.transform.localToWorldMatrix`.
   - Call `RecalculateBounds()` and `UploadMeshData(false)`, save as a fresh asset under `<WorkFolder>/Meshes/` via `AssetDatabase.CreateAsset` (never overwrite an existing mesh asset via `EditorUtility.CopySerialized`), assign `sharedMesh`, `bones`, `rootBone = targetHips`, `probeAnchor = targetChest`, and `localBounds = fit.bounds`, deactivate the empty donor armature, and enable required vendor layering BlendShapes.

## Stage 2: Precision Local Refitting And Multi-Layer Clearance

- **Fit strictly inside-out**: Resolve geometry clearance in physical layer order so outer edits never fight moving inner layers:
  `Evaluated Body -> Innerwear -> Shirt/Top -> Vest/Blazer -> Skirt/Bottom -> Outer Coat -> Rigid Surface Accessories (brooches, chains, badges)`.
- **Check body-posture BlendShape mismatch before stretching footwear or sock meshes**: Flat socks or flat shoes authored for neutral flat-foot posture will poke through at the toes and sole if the target avatar's body defaults to heeled/pointed-foot BlendShapes (e.g., heel-lift or foot-down shapes at `100`). Brute-force sole stretching often leaves residual poke-through and distorts the sole silhouette. Instead, attach a `ModularAvatarShapeChanger` directly to the footwear/sock renderer using **`ShapeChangeType.Set` only (never `Delete`)** to reset conflicting foot-posture shapes (`0`) and enable scoped vendor foot/toe shrink shapes (`100`) strictly while that garment and its outfit are active. Modular Avatar compiles this into reactive `MA Responsive` FX layers gated by the garment and outfit `ActiveSelfProxy` chain—adding **0 synced parameter bits**, deleting **0 body vertices**, leaving vendor FBX/prefabs untouched, and automatically restoring default heeled/barefoot posture when socks are toggled off or outfits switch. Verify in an NDMF baked clone that `CalcTotalCost()` is unchanged, body vertex count is intact, `MA Responsive` layers couple both proxies, baked sole protrusion is `0` (`maxPoke = 0.00 mm`), and upward sole + front/side ankle cuff renders pass visual review.
- **Horizontal cross-section radial slice refitting (tight tubes: socks, boots, sleeves)**:
  1. Bake the evaluated target body mesh (with active body BlendShapes applied), transforming into consistent avatar space without double-scaling `BakeMesh(mesh, true)` output (`Matrix4x4.TRS(smr.transform.position, smr.transform.rotation, Vector3.one)`).
  2. Slice body and garment meshes into thin horizontal rings (e.g., `1.5 mm` Y-steps).
  3. At each garment vertex height `y`, interpolate adjacent body rings, compare radial distance `r_garment` vs. `r_body + clearance` from the local cross-section center (clamped against runaway expansion), and transform the world/avatar offset back into bind space via `M_skin_v.inverse.MultiplyVector(offset)` (applying compatible smoothing and verifying BlendShape interactions).
- **Sleeve slimming and collar depth**: Taper sleeves radially around the local `UpperArm -> LowerArm -> Hand` axis with smooth longitudinal falloff; adjust collar opening in local neck/chest coordinates so neck skin and hair clear cleanly without flattening lapel thickness.
- **Directional sector trims over global inflation**: When inner cloth clips an outer shell in one zone (such as a rear skirt hem poking through a coat back), apply a smooth azimuth- and height-gated trim only to that zone so approved front and side silhouettes keep exact `0.000 mm` delta. Check source FBX submeshes first before editing tiny symmetric dots or vent shadows.
- **Re-pin surface accessories after garment edits**: After pulling coat or bodice surfaces inward or outward, re-project rigid/layered accessories (brooches, pins, chains) along the updated garment surface normal so they sit flush without sinking or floating.

## Stage 3: Garment Dynamics, Lighting, And Wardrobe Integration

- **Tune PhysBones before adding large `Hips` colliders**: Balance outer-coat vs. inner-skirt `VRCPhysBone` `radius` and `pull` per chain so layered cloth moves cleanly in sync without stiff front-panel ballooning.
- **Match material lighting and `probeAnchor`**: Clone vendor materials into `<WorkFolder>/Materials/`, copy reference shader light clamps (`VrcAvatarIntegration.CloneMaterialLighting`), and confirm `probeAnchor` resolves to the target `Chest` in dark, neutral, and bright lighting.
- **Pair toggles with shrink BlendShapes and preserve existing systems**: Wire the adapted outfit into the avatar's `ClothingSet` `Int` selector and per-piece `Bool` toggles in cloned versioned FX/menus/parameters (`<= 8` controls/page, `<= 256` synced bits). Automatically link outer-layer toggles (coat, blazer) to inner-layer shrink BlendShapes (`For_Coat`, `For_Blazer`) so exposed shirts/skirts expand cleanly when outer layers are toggled off, and verify existing posing/locomotion systems, shared accessories, and AFK remain intact.
- **Validate in VRChat-faithful conditions**: Test idle, raised arms, crouch, and walking poses with `GestureManager` or a 2-layer `PlayableGraph` (`Base` Locomotion + masked `FX`) and settled Play-Mode PhysBone captures (`Time.time > 2.0f`) per [fit-lighting-and-validation.md](fit-lighting-and-validation.md).
