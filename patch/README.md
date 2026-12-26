# patch/

| what | where | when |
|---|---|---|
| kernel-6.6 compatibility fixes | `patch/kernel-6.6/` | always |
| SELinux permissive | `patch/permissive/` | `permissive: true` |
| extra patches | `patch/*.patch` | `custom_patches: true` |

`ci/prepare.sh` applies them in this order.

A patch in `patch/*.patch` may use paths relative to `src/` (`kernel/...`, `kernel-6.6/...`, `vendor/...`)
or relative to the kernel tree (`drivers/...`, `security/...`).

```bash
git diff --relative=src/kernel-6.6 -- src/kernel-6.6/drivers/foo/bar.c > patch/my-fix.patch
```
