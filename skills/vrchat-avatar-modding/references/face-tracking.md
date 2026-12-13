# Face tracking, gestures and preset expressions

Identify the installed tracking system, SDK version, input protocol and actual menu bindings. Use these defaults unless the user requests different behavior.

## Choose one facial driver

Keep the user's tracking preference separate from the active driver. Reuse the preset selector after checking its toggle values and cancellation value. A gesture lock, a fixed preset and a frozen live expression are different features.

| Preset | Tracking preference | Active driver |
| --- | --- | --- |
| None | Off on first use | Gesture expressions with normal voice lip sync |
| None | On | Live tracking for mapped channels. Keep finger motion and unrelated gesture actions working. |
| Selected | Either | Preset animation takes priority over both. Respect its blink and lip-sync settings. |

- Use a saved Bool for the preference. Verify its default and network sync settings. Selecting a preset must leave the preference intact. On cancellation, resume the current preference even if it changed during the override. Check whether a saved preset could mask tracking after a world change.
- Audit Any State and local transitions, expression groups, locks, lip-sync blockers and eye/mouth Tracking Control. Require no preset on every path into tracking. Allow direct transitions from tracking to a preset and between presets.
- For native tracking, check descriptor mesh references, face and viseme mappings and per-state blend set weights. Set the tracking weight to zero during gestures and presets. Avoid driving the mouth twice. For third-party systems, follow their controller logic and avoid installing competing drivers.
- Enter tracking from an expressive gesture. Clear residual channels to their original neutral values without resetting face customization or ears. Avoid continuously writing neutral values over live input. Verify the current gesture returns on exit.

## Preserve custom eyes

Work on a copy. Record the original mesh, shape names, bindings, eye material slots and texture references. After replacing a mesh, check bones, eyelids, gaze, visemes and existing animation paths. Inspect clips and blend trees for material swaps, texture, color and UV curves. Compare source and baked material properties and textures even when materials were cloned. Distinguish eyelid occlusion from texture replacement. Report reference checks separately from rendered inspection.

## Verify the built avatar

1. Process a duplicate through NDMF or the project's build pipeline. Resolve every nonempty face and viseme mapping against the meshes referenced by the baked descriptor. Check missing bones, menu parameters, sync cost and behavior weights.
2. If optimization freezes, renames or merges required shapes, preserve them or repair the mappings. If needed, disable only the affected optimization on the target copy, document the performance tradeoff and rebuild.
3. Deduplicate preset values from the actual menu. Exercise both hands in combination, change gestures while tracking, select each preset from both modes, switch presets and cancel. Check local and remote paths. Compare the active expression clip, shape weights and materials. Ignore differences in layers that do not affect output.
4. Report pass counts, failures and untested paths. Derive expectations from the current avatar. Editor simulation alone cannot verify hardware input, persistence across worlds or remote client behavior. Obtain authorization before uploading.
