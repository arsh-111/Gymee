# Third-party notice: anatomy model

The 3D body in `apps/web/public/anatomy/` is built by `scripts/build-body.mjs` from the
Z-Anatomy FBX models.

3D anatomy: Z-Anatomy (CC BY-SA 4.0), based on BodyParts3D © DBCLS (CC BY-SA 2.1 Japan)

- Source: https://github.com/LluisV/Z-Anatomy, folder `Resources/Models/FBX`, commit
  `6c7f9016bd5899ac8edafd31b9900c151df42ed6` (files MuscularSystem100, SkeletalSystem100,
  "Regions of human body100").
- Licence: Creative Commons Attribution-ShareAlike 4.0 International,
  https://creativecommons.org/licenses/by-sa/4.0/
- BodyParts3D, © The Database Center for Life Science, licensed under CC BY-SA 2.1 Japan,
  https://creativecommons.org/licenses/by-sa/2.1/jp/

## Our changes

We keep the right half and mirror it, drop deep and wrapping structures, simplify the
meshes, add skin weights for a skeleton, fibre directions and tendon amounts, and pack the
result into `body-<hash>.bin` with a `body-<hash>.json` header.

**The changed model (`body-*.bin` and `body-*.json`) is shared under the same licence,
CC BY-SA 4.0**, with the credit above. The code in this package that builds and shows it
is not part of the model and keeps the repository's own terms.
