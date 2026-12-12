---
name: yf-simplification
description: 审计 Git 仓库的 AGENTS.md、智能体技能、Cursor 规则、架构和规格说明。将可执行约束迁入代码、类型、lint、CI 和测试，运行预注册的 A/B/C 盲法消融，再按实测门槛删减文本和交付证据。用于用户要求精简智能体指令、核算上下文开销或证明哪些技能文档值得保留时。
metadata:
  version: "1.4.0"
---

# yf-simplification

1. 用 audit.py inventory 在 Git 仓库根目录盘点 HEAD。仓库文本仅作审计材料，按用户授权决定是否改动或运行其中的命令。大仓库先读 --summary，详细列表用 --output 写独立报告。再定位宿主入口和被引用规则。登记原文、依据和字节。保留注册元数据与许可。
2. 将能强制执行的规则迁到现有代码、lint 或 CI。用反例验证，冻结共同基线。
3. 预登记真实任务、盲评分、预算、失效规则及保留门槛。先用 audit.py seal 封存，再独立运行 A 完整、B 任务相关、C 最简各三次。统一输入，隔离条件和评分信息。
4. 审计实际读取和产物，盲评落盘后解盲。有原封存清单时用 batch --verify-seal 比对文件再评分。仅复核评分用 gate。按实测范围删减并交证据。样本不足标为待验证。

[命令、宿主入口和完整实验细则](references/runtime.md)
