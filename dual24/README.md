# sheng dual24 A740 test

Dated source snapshot for one modified 24 GiB / 1 TB device, macOS 27.3
(26C5035r), 16 KiB CPU and 4 KiB GPU pages. This build has no hardware
verification. See profile.json for source revisions. The sheng merge includes
#330 and #339, the core includes #452, and both copies of NativeMetal include
#138, #144 and #145. The board also pins the updated Wi-Fi, camera, Iris,
USB and SM8550 sources.

Use the dual24-arm.yml job on this test branch. It validates the selected
revisions, applies the four downstream patches and tests the storage parser.
It builds on macos-26 with a 21472 MiB dynamic window cap and a placement
floor of 0x8c0000000. The manual menu provides Boot and a fixed 16 GiB
fallback. Both use existing Data. The menu omits the erase action. A new
seed is generated in CI, so compatibility with older Data must be verified
separately before any boot. No installation or upgrade is performed.
The Intel workflow remains out of scope. Avoid stock packaging workflows
and single-system flash instructions.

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

此分支只通过 dual24-arm.yml 构建。内存窗口下界为 0x8c0000000，
上限 21472 MiB。手动菜单保留正常启动和 16 GiB 回退，移除初始化入口。
测试包使用独立生成的种子。升级前需要单独核对既有 Data、身份和根镜像。
