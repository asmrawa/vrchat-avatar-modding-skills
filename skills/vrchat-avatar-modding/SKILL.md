---
name: vrchat-avatar-modding
description: "在 Unity 制作 VRChat 化身的 2D 纸片人换装与批量生产、分层 PSD、3D 衣柜、ABT 画笔、眼睛特效、面捕与手势互斥、固定预设表情、图标封面和多场景变体，验证 FX 与授权的 SDK 发布。"
---

# VRChat Avatar Modding

Use this workflow to integrate outfits, hair, props, toggles, material/texture edits, and optimizations on a VRChat Unity avatar safely and deterministically. Never assume asset names, folder layouts, body variants, or menu structures; discover them from the live project each time.

## Read The Matching Reference First

Load only the references relevant to the user's request before editing:

| Task | Reference |
| --- | --- |
| Unity MCP connection, multi-instance targeting, `unity_execute_code` safety | [references/unity-mcp-operations.md](references/unity-mcp-operations.md) |
| C# automation patterns (NDMF, Modular Avatar, menu cloning, baked audits) | [references/unity-editor-automation.md](references/unity-editor-automation.md) |
| Face tracking, gesture exclusion, preset overrides, custom eyes | [references/face-tracking.md](references/face-tracking.md) |
| Menus, FX controllers, Bool/Int toggles, exclusions, defaults, restoration | [references/toggle-implementation.md](references/toggle-implementation.md) |
| Multi-outfit wardrobes, shared accessories, mesh splitting, skin rebinding | [references/wardrobe-and-shared-accessories.md](references/wardrobe-and-shared-accessories.md) |
| Cross-avatar clothing adaptation in Unity (donor selection, joint-warp retargeting, BlendShape/collider/constraint remap, radial refit, layering) | [references/cross-avatar-clothing-fitting.md](references/cross-avatar-clothing-fitting.md) |
| Replacement hair/parts disappearing or floating during AFK or actions | [references/afk-and-replacement-parts.md](references/afk-and-replacement-parts.md) |
| Hand props, grip alignment, contacts, constraints, multi-gimmick coexistence | [references/props-and-gimmicks.md](references/props-and-gimmicks.md) |
| Local fit, precise coordinate offsets, lighting/probe mismatch, offscreen checks | [references/fit-lighting-and-validation.md](references/fit-lighting-and-validation.md) |
| Registered PSD or assigned PNG, layered texture editing, Pillow masked recolor/decals, GPT Image UV atlas generation, and Unity material acceptance | [references/psd-texture-workflow.md](references/psd-texture-workflow.md) |
| Hand-drawn 2D paper-avatar outfits, editable PSDs, reference-based prompts, and wardrobe material switches | [references/paper-avatar-outfits.md](references/paper-avatar-outfits.md) |
| 纸片人量产、同款多角色、多套衣装、表情道具组合导出与逐项返修 | [批量制作与检查](references/paper-avatar-batch.md) |
| Reproducible texture, clone isolation, FX, NDMF, garment checks, and live fit follow-up | [references/validation-workflows-and-results.md](references/validation-workflows-and-results.md) |
| Parameter compression, sync bit widths, duplicate menu icons, SDK height warnings, pose leakage, AAO/BlendShapes, particles, mipmaps, WD | [references/avatar-height-and-performance.md](references/avatar-height-and-performance.md) |
| Work versions, checkpoints, `SaveAssetIfDirty`, NDMF re-entrancy guard, backups | [references/versioned-work-and-rollback.md](references/versioned-work-and-rollback.md) |
| Independent Blueprint IDs, SDK build/upload triage, thumbnails, offline CLI tools | [references/publishing-and-offline-tools.md](references/publishing-and-offline-tools.md) |
| ABT 画笔、指尖和调色盘、触摸与防拉伸、MMD 面部 | [交互和表情](references/avatar-interactions.md) |
| 眼睛图集、流星、分辨率、菜单图标与模型封面 | [视觉验收](references/visual-assets.md) |
| 多场景维护、互斥回退、交接、版本差异与状态表 | [版本和状态核验](references/variant-verification.md) |

只读定位优先用 read-vrc-unity-project。症状诊断用 vrchat-project-audit-and-repair。单独切场景时仅切换和回读目标，保留已有未保存修改。用户说停止、只看或只写交接时，立即冻结工程写入。预览、应用、构建和上传按本次范围逐项记录。

For texture edits, read the full PSD workflow before changing assets.
For 2D paper-avatar outfits, create or update an editable layered work PSD and export the Unity textures from it. When the only approved source is a PNG, place it on a locked baseline layer in a new PSD and keep the outfit edits on separate masked layers.

## Bundled Scripts

- [scripts/VrcAvatarIntegration.cs](scripts/VrcAvatarIntegration.cs): Parameterized clip/controller cloning, float-allowlist material lighting copies, and rest-pose-preserving skin rebinding. Copy into a project `Assets/VRCWork/Editor/` folder only when needed.
- [scripts/VrcAvatarIntegrationSelfTest.cs](scripts/VrcAvatarIntegrationSelfTest.cs): Synthetic unit test harness for `VrcAvatarIntegration` (never touches scene avatars).
- [scripts/VrcMaterialSwap.cs](scripts/VrcMaterialSwap.cs): Safe work-folder-only texture/color swap helper using `AssetDatabase.SaveAssetIfDirty`.
- [scripts/vrc_project_audit.py](scripts/vrc_project_audit.py): Offline CLI to detect shared Blueprint IDs across scenes/prefabs and audit synced expression parameter bit budgets.
- [scripts/vrc_build_log.py](scripts/vrc_build_log.py): Offline CLI to summarize Unity/VRChat SDK errors from `Editor.log` without dumping raw logs.
- [scripts/vrc_texture_tool.py](scripts/vrc_texture_tool.py): Offline Pillow CLI for masked recolor, candidate compositing, gutter cleanup, and pixel and PNG color metadata checks.
- [scripts/vrc_gpt_texture_edit.py](scripts/vrc_gpt_texture_edit.py): Optional standard-library Images API client for original-atlas edits and offline dry runs.
- [scripts/vrc_variants.py](scripts/vrc_variants.py) checks on-disk bindings, variant coverage and observed transitions against an explicit plan.
- [scripts/vrc_paper_batch.py](scripts/vrc_paper_batch.py) checks or exports independent PNG states from approved paper-avatar masters. Default is read-only.

## Fast Operating Loop

Follow this loop unless the user only requested read-only research or review (use `vrchat-project-audit-and-repair` for read-only audits):

1. **Confirm scope & connect**: Determine whether the user wants a plan, inspection, local edit, preview, build, or upload. If Unity MCP is available, call `unity_list_instances`, select the verified instance, and pass its `port` on every call. Confirm active scene, Play Mode, compilation status, and dirty state.
2. **Discover facts**: Inspect `VRCAvatarDescriptor`, humanoid `Animator`, armature root, existing FX/menus/parameters, Modular Avatar / NDMF components, and target outfit/prop dependencies.
3. **Isolate a rollback point**: In Edit Mode, checkpoint or save-as a versioned work scene and work folder (e.g., `Assets/VRCWork/<Avatar>/<vNN_Topic>/`). Clone any mutable controllers, clips, menus, parameters, materials, or meshes into the new version so previous versions stay intact.
4. **Implement cleanly**: Prefer non-destructive VRChat tooling (VCC/VPM, NDMF, Modular Avatar, lilToon/Poiyomi) over manual rig surgery. Preserve vendor source assets, parameter names, and unrelated user edits.
5. **Align defaults & validate**: Synchronize defaults across scene active states, `VRCExpressionParameters`, `ModularAvatarParameters`, and the NDMF-baked output. Run static, baked bone, control-coverage, PhysBone, and visual/pose checks.
6. **Test without polluting the work scene**: Perform animation sampling, hip/arm pose tests, and NDMF build-clone audits on temporary clones or disposable scenes—never leave sampled animation poses baked onto the work scene's rest skeleton. Respect explicit user preferences against entering Play Mode or changing camera perspective.
7. **Save, read back, and report**: Save owned work assets and the target work scene, re-read persisted paths/references, and report four items: **version & file locations**, **exact changes made**, **verification level achieved**, and **remaining in-game/user actions**.

## Core Safety Rules

- **Use the matching layered source**: Verify the PSD against the atlas actually bound in Unity. When a matching PSD can be edited, make local changes in a versioned copy and export from it. Follow an explicit request to edit the PNG directly.
- **Preserve hair gloss and art direction**: Treat a hair color or streak request as color-only unless the user asks to repaint the artwork. Retain the approved strand texture, outline, highlight position and shape, and shader lighting response. Compare matched Unity renders before accepting the edit.
- **Work from verified facts**: Never infer toggle polarity, bone bindings, or shader properties from names alone; read animation curves, FX conditions, bone weights, and resolved components.
- **Keep vendor assets intact**: Never edit or delete original vendor prefabs, FBX files, textures, controllers, or packages unless explicitly instructed.
- **Adapted vs. unadapted clothing**: Treat a clothing package as adapted only when its target avatar, armature, and proportions actually match. Do not silently shrink or delete the body when the user asked to fit the garment. Do **not** auto-route to `vrchat-clothing-rebuild` by default—only suggest it as an experimental opt-in option when the user explicitly requests Blender mesh reconstruction after backing up the project.
- **Separate build, preview, and publish**: Never run SDK upload, publish, overwrite a Blueprint ID, or delete source assets unless explicitly requested for the current task.
- **Strict account & credential boundary**: Never ask for, log, store, script, or type VRChat passwords, 2FA/OTP codes, browser cookies, or auth tokens. Always hand off SDK login, 2FA, CAPTCHA, and ownership confirmations to the user in the visible Unity VRChat SDK Control Panel. Keep presigned upload URLs out of logs, reports, and chat.

## Standard Outfit Integration Checklist

1. **Base avatar**: Instantiate the full base avatar prefab when original outfits/toggles must remain working; avoid stripped demo/"naked" prefabs unless requested.
2. **Attach outfit**: Place the outfit prefab under the avatar root with zero local position, identity rotation, and unit scale (unless the vendor requires another location). Point `ModularAvatarMergeArmature` at the avatar armature; keep intentional local prop/weapon bones.
3. **Controllers**: Keep the base FX controller on the descriptor and merge outfit FX via Modular Avatar / NDMF. Preserve layer order and Write Defaults conventions.
4. **Menus & parameters**: Append outfits cleanly under a submenu (respecting the 8-control-per-page SDK limit). Translate display labels only when asked—never rename parameters without migrating every menu, FX condition, driver, and Contact reference. Keep total synced parameter cost at or below `256` bits (`CalcTotalCost()` on the baked descriptor).
5. **Defaults & mutual exclusion**: Prevent default outfit overlap. If an MA add-on root must stay active for build components, hide only its renderer-bearing children. Sync body-size variants across blendshapes, expression defaults, MA defaults, and size-specific PhysBones.

## Validation Gates by Scope

Select applicable checks for the change. A texture draft needs image verification. A scene-only request needs active scene readback. Apply the full integration checks to outfit installations.

For face tracking, verify every mapped shape after optimization and test preset priority, gesture recovery, and eye materials using [the face tracking checklist](references/face-tracking.md).

Run all relevant checks after any substantial change:

1. **Menu & parameter audit**: Verify menu entries, page capacity (`<= 8`), matching parameter names/types, and baked synced bit cost (`<= 256`).
2. **FX & binding audit**: Confirm base and outfit FX conditions exist after merge and animated paths resolve in the baked hierarchy (counting ancestor active/scale controls as valid visibility drivers).
3. **NDMF baked bone audit**: Duplicate and process with NDMF; confirm `0` missing/null bones and that body-clothing bones resolve into the avatar armature.
4. **PhysBone & duplicate audit**: Distinguish `VRCPhysBone` component count from transform bone count; remove only proven exact duplicate components in work assets while preserving intentional dynamics.
5. **Default & radial sync audit**: Confirm source scene, `VRCExpressionParameters`, `ModularAvatarParameters`, and baked descriptor all agree on initial state and toggle round-trips (`default -> on -> off -> on`).
6. **Visual / behavioral check**: Use Gesture Manager when interactive testing is wanted, or isolated offscreen pose renders (proving geometry actually changed between poses) when Play Mode is declined.

## Completion Criteria

Deliver:
- Saved versioned work scene, owned work assets, and optional work prefab with an intact rollback point.
- Unmodified vendor source assets and preserved unrelated user changes.
- Concise summary of parameter budget, baked bone check, default/radial sync, and visual/pose results.
- Explicit separation between static checks, Unity-resolved checks, NDMF/SDK local build results, and unverified VRChat in-game behavior.
- For visual edits, report the measured checks and the visual review separately. If the images cannot be inspected, link any captured comparisons and mark visual review as pending.
