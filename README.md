# Fellowship Grouping Tool

把团契成员分成人数均衡的小组：每组有核心同工、足够的查经同工，男女 / 已婚 / 基督徒比例接近全体平均，并尽量满足「希望同组」「希望不同组」的心愿。也可以在已有的部分分组上补完。

## 运行

```bash
python3 -m venv h2
h2/bin/pip install -r requirements-dev.txt
h2/bin/streamlit run app.py
```

浏览器打开 http://localhost:8501 。需要 Python 3.10 或以上。

## 名单格式（Excel .xlsx 或 CSV）

| 列 | 必填 | 说明 |
|---|---|---|
| `name` | ✓ | 姓名，必须唯一 |
| `is_core` | ✓ | 核心同工：TRUE/FALSE 或 是/否 |
| `is_bible_leader` | ✓ | 查经同工：TRUE/FALSE 或 是/否 |
| `experience` | ✓ | 带查经的经验：`senior` / `mid` / `new` / `none`，留空 = `none` |
| `attendance` | ✓ | 出席率，0 到 1 之间（如 0.75），也可写 75% |
| `gender` | ✓ | `M` / `F`，或 男 / 女 |
| `married` | ✓ | TRUE/FALSE 或 是/否 |
| `christian` | ✓ | TRUE/FALSE 或 是/否 |
| `spouse_name` | | 配偶姓名，夫妻尽量同组 |
| `together_with` | | 希望同组的人，逗号分隔，如 `王五,赵六` |
| `apart_from` | | 希望不同组的人，逗号分隔 |
| `group` | | 固定组号；留空由系统安排 |

没有名字的空行会被跳过。下载的结果第一张表「全部」带 `group` 列，可以修改后直接重新上传。

也可以粘贴 Google 表格或个人 OneDrive 的共享链接（需共享为「知道链接的任何人都可查看」）。

## 规则

- **不会违反**：固定的人留在固定的组；「已完成」的组不再加人；每组人数不超出「均分人数 ± `max_size_diff`」；有核心同工的组不会被换走最后一位核心同工。
- **按权重取舍**（`config/default.yaml`，页面上可调）：查经同工不少于最低人数（罚得最重）、同组 / 不同组心愿、夫妻同组、预计出席人数和各项比例均衡、名单人数接近均分。
- **比例的口径**：`balance_by_attendance: true`（默认）时，男女 / 已婚 / 基督徒比例、同工人数和同工质量都按预计出席加权，即看一次聚会里大概的情况；`false` 时按名单人头。最低查经同工人数始终按名单人头。
- **人数浮动**：`max_size_diff: 1` 时，平均 14 人的组可以是 13–15 人。只有在能让出席人数或比例更均衡时才会偏离（偏离一人扣 `size` 权重的分）；设为 0 则每组人数完全平均。
- 同样的设置和「随机种子」得到同样的结果；换一个种子可以得到另一种分法。

## 开发

```bash
h2/bin/python -m pytest
```

| 模块 | 作用 |
|---|---|
| `grouping/loader.py` | 读取并检查名单 |
| `grouping/relations.py` | 同组 / 不同组关系 |
| `grouping/constraints.py` | 分组前检查输入、分组后检查结果 |
| `grouping/initializer.py` | 各组人数和初始分配 |
| `grouping/metrics.py` | 比例、同工人数等指标（按人头 / 按预计出席） |
| `grouping/scorer.py` | 一组的得分 |
| `grouping/optimizer.py` | 随机交换优化 |
| `grouping/report.py` / `exporter.py` | 网页表格和 Excel 导出 |
| `grouping/cloud.py` | 从共享链接下载名单 |
