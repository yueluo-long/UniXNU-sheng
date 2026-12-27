# sheng dual24

Experimental downstream build of UniXNU-sheng v1.0.1, macOS 27.3 (26C5035r),
NativeMetal, 16 KiB CPU and 4 KiB GPU pages. For one 24 GiB / 1 TB layout
only. No hardware boot or installation is claimed.

This branch backports [the upstream display fix](https://github.com/UniXNU/UniXNU-sheng/commit/a1622b05998251b495c1bd7f4837340d0676bd72)
and tests for the missing standby readiness symbol required by the v1.0.1
GopFramebuffer pin. All companion revisions remain those of v1.0.1.

Use only the dedicated workflows. The Intel workflow builds source updates.
The macos-26 workflow runs on a change to dual24-arm.yml. Both use the same
source and image configuration. Each checks every companion revision, applies
the firmware, loader, UFS and packaging patches, and tests the real GPT parser
and write checks with simulated sectors before compiling. Stock workflows do
not apply these patches. Do not use the single-system flash instructions.
This workflow never accesses a tablet, a recovery, Fastboot or a disk image
from the owner.

The GPT uses 4096-byte sectors. Android userdata is at 3094592..70203647.
The only accepted root target is unixnu at 70203648..249357055, with Linux
filesystem type and zero flags. Both GPT copies must agree. The persistent
Data store is 665 GiB plus metadata. Its end stays 1 GiB below the end of
unixnu. The final 288 MiB are reserved for log and export. Each write is
checked against its own window. A missing or unexpected layout fails closed.

The build generates a fresh Data seed on each run. Do not mix seeds, payloads,
kernels or policies across runs. It generates an administrator password and
platform seed on the runner, without using account secrets. Only the sealed
archive is uploaded. The recipient file contains a public age recipient only.
For a different recipient use your own branch and public key. Never commit
an age identity, a device GPT, firmware dump, seed, account or private key.

The complete raw root is built and hashed on the runner. To avoid shipping
the OS volume contents, the encrypted archive contains its header, window
digests, verification objects and build report. Locally reconstruct the three
windows from the matching OS image and verify all six objects, all padding
and the full image SHA-256 before considering any installation. A mismatching
root image must be rejected.

## 双系统实验版本

仅用于上述 24 GiB 内存、1 TB 存储和固定 GPT 布局。没有实机启动结论。
只能使用 dual24 专用工作流。不要执行上游单系统安装指令，也不要改写安卓
userdata。固件按实测内存区间裁剪，跳过两段高位内存间的孤立区域。
驱动核对主备分区表、独立分区及写入范围。每次构建都生成新的 Data 种子。
本地重建根镜像后必须与本次云端生成的完整镜像哈希一致。

保留 v1.0.1 基线和依赖，仅回移了上游 PR #339 的显示待机状态函数修复及测试。
