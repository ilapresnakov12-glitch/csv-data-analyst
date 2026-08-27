# GitHub 发布教程

本教程将当前目录作为一个新的 GitHub 仓库发布，并创建 `v1.0.0` 首发 Release。

## 发布前检查

发布前先完成以下确认：

1. 确认公司、学校或项目管理要求允许公开发布此项目；
2. 确认仓库中不含真实业务 CSV、个人信息、账号凭证、内部路径、测试输出或截图；
3. 确认 `README.md`、`LICENSE`、`SKILL.md` 和 `VERSION` 已检查完毕；
4. 在本地运行一次通用样例和产物校验器。

```bash
python3 -m pip install -r requirements.txt
python3 scripts/analyze.py examples/equipment_inspection_sample.csv --output-dir ./output/pre_publish_check
python3 scripts/verify_output_manifest.py --output-dir ./output/pre_publish_check --expected-mode general
```

校验完成后，不要提交 `output/` 目录；它已被 `.gitignore` 排除。

## 第一步：在 GitHub 创建空仓库

1. 登录 GitHub，点击右上角 **New repository**。
2. Repository name 填写：`csv-data-analyst`。
3. 选择 Public。
4. 不勾选 GitHub 自动创建的 README、`.gitignore` 或 License；当前目录已包含这些文件。
5. 点击 **Create repository**。

本项目的公开仓库地址为：

```text
https://github.com/Errriclin/csv-data-analyst.git
```

## 第二步：初始化并推送代码

在终端进入当前目录：

```bash
cd /path/to/csv-data-analyst
git init
git add .
git status
git commit -m "feat: initial public release v1.0.0"
git branch -M main
git remote add origin https://github.com/Errriclin/csv-data-analyst.git
git push -u origin main
```

如果你已经配置 SSH，也可将 `git remote add origin` 一行替换为：

```bash
git remote add origin git@github.com:Errriclin/csv-data-analyst.git
```

推送完成后，打开 GitHub 仓库页面，确认 README 正常显示、目录结构正确、没有 `output/` 或真实业务数据。

## 第三步：创建 v1.0.0 标签和 Release

在当前目录执行：

```bash
git tag -a v1.0.0 -m "CSV Data Analyst v1.0.0"
git push origin v1.0.0
```

然后在 GitHub 仓库页面：

1. 打开 **Releases**，点击 **Draft a new release**；
2. 选择已有标签 `v1.0.0`；
3. Release title 填写：`CSV Data Analyst v1.0.0`；
4. 在发布说明中概括六项能力：通用、业务、营销、建模、大数据、趋势预测；
5. 上传同级发布目录中的 `csv-data-analyst-v1.0.0.zip`；
6. 点击 **Publish release**。

## 第四步：从 GitHub 安装到 WorkBuddy

使用者可以在 Release 页面下载 `csv-data-analyst-v1.0.0.zip`，然后：

1. 打开 WorkBuddy 的技能管理页面；
2. 选择导入本地 Skill 或上传 ZIP；
3. 选择 ZIP 文件并启用 `csv-data-analyst`；
4. 新建对话，上传 CSV，用自然语言描述分析任务。

若使用本地目录安装，解压后将 `csv-data-analyst` 放到：

```text
~/.workbuddy/skills/csv-data-analyst
```

再重启 WorkBuddy 或刷新技能列表。

## 后续版本发布

每次新版本建议保持以下步骤：

1. 更新 `VERSION`、`SKILL.md` 中的公开版本信息和 README；
2. 完成样例分析与产物校验；
3. 运行 `git status`，确认没有把真实数据或生成结果加入提交；
4. 提交代码并创建新的语义化标签，例如 `v1.1.0` 或 `v1.0.1`；
5. 在 GitHub Release 页面上传对应版本的 ZIP。

建议使用语义化版本：

- `v1.0.1`：修复问题，不改变核心能力；
- `v1.1.0`：新增兼容的功能；
- `v2.0.0`：存在不兼容的接口、产物或使用方式变化。
