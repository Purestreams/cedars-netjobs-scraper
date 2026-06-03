# HKU CEDARS NETjobs 职位抓取与筛选工具

[English](README.md) | 中文

一套用于抓取、筛选和浏览 [HKU CEDARS NETjobs](https://web2.cedars.hku.hk/jobs/) 职位信息的工具集。

![Job Viewer Screenshot](docs/screenshot.png)

## 功能

- **`scrape_jobs.py`** — 并发抓取器（基于 Playwright），支持自定义搜索条件（职位类型、STEM 等）
- **`screen_jobs.py`** — LLM 智能筛选，将抓取的职位与你的简历进行匹配评分
- **`fetch_missing.py`** — 增量抓取，仅获取尚未收录的职位
- **`retry_failed.py`** — 重试之前失败的抓取任务（降低并发数）
- **`job_viewer.html`** — 暗色主题的浏览器 UI，支持拖拽导入、筛选、追踪投递状态

## 环境要求

- Python 3.14+
- [uv](https://docs.astral.sh/uv/)（推荐）或 pip
- HKU Portal 账号（用于 CEDARS NETjobs 登录）

## 快速开始

```bash
# 克隆仓库
git clone https://github.com/Purestreams/cedars-netjobs-scraper.git
cd cedars-netjobs-scraper

# 安装依赖（uv）
uv sync

# 或使用 pip
pip install playwright
playwright install chromium

# 复制模板文件
cp cookies.json.template cookies.json
cp job_descriptions.json.template job_descriptions.json

# 运行抓取器（会弹出浏览器窗口用于 HKU 登录）
python scrape_jobs.py
```

## 使用说明

### 1. 抓取职位

```bash
python scrape_jobs.py
```

首次运行时会弹出 Chromium 窗口，需要通过 HKU Portal 登录。登录后 cookies 会保存到本地，后续运行无需重复登录。

抓取流程：
1. 访问 CEDARS 搜索页面
2. 自动翻页遍历所有结果
3. 并发抓取每个职位详情页（默认 8 个并行标签页）
4. 结果保存到 `job_descriptions_stemN.json`

如需修改搜索条件（如 STEM 状态、职位类型），编辑 `scrape_jobs.py` 顶部的常量：

```python
OUTPUT_FILE = Path(__file__).parent / "job_descriptions_stemN.json"
```

并更新 `target_url` 中的搜索参数。

### 2. LLM 智能筛选

```bash
# 设置 API 凭证
cp .env.template .env
# 编辑 .env 文件，填入你的 API_URL 和 API_KEY

# 运行筛选
python screen_jobs.py
```

筛选器会读取你的简历（JSON Resume 格式，位于 `personalinfo/`），将每个职位发送给 LLM 进行匹配评估。输出包含匹配分数、类别（graduate/intern）和评估理由。

### 3. 增量抓取 / 重试失败

```bash
python fetch_missing.py   # 仅抓取尚未收录的职位
python retry_failed.py    # 重试之前出错的职位
```

### 4. 查看结果

在浏览器中打开 `job_viewer.html`，将 `job_descriptions_*.json` 或 `job_screened.json` 文件拖入即可浏览。

功能：
- 暗色主题卡片网格布局
- 按状态、分数、关键词筛选
- 详细的职位弹窗视图
- **✅ 已投递 / ⭐ 收藏** — 勾选标记已投递或收藏的职位，状态自动保存到浏览器 localStorage
- **💾 Save** — 导出追踪数据为 `job_tracking.json`
- **📂 Load** — 导入之前保存的追踪文件
- `Applied` / `Fav` 筛选按钮，快速查看已投递或收藏的职位

## 项目结构

```
cedarsJobs/
├── scrape_jobs.py          # 主抓取器
├── screen_jobs.py          # LLM 职位筛选器
├── fetch_missing.py        # 增量抓取
├── retry_failed.py         # 重试失败任务
├── check_stem.py           # 工具：检查 STEM 字段值
├── check_fields.py         # 工具：检查职位字段
├── job_viewer.html         # 浏览器职位查看器
├── main.py                 # 入口文件（占位）
├── pyproject.toml          # 项目配置与依赖
├── cookies.json.template   # Cookies 模板
├── job_descriptions.json.template  # 职位数据模板
├── .env.template           # API 凭证模板
└── personalinfo/           # （已 gitignore）个人隐私数据
    ├── cookies.json
    ├── job_descriptions*.json
    ├── job_screened.json
    └── *.json              # 你的简历
```

## 环境变量

| 变量 | 说明 | 使用者 |
|------|------|--------|
| `API_URL` | LLM API 端点 | `screen_jobs.py` |
| `API_KEY` | LLM API 密钥 | `screen_jobs.py` |

## 注意事项

- **`personalinfo/`** 已被 gitignore — 你的 cookies、抓取数据和简历不会被上传。
- 模板文件（`.template`）展示了每个数据文件的预期格式。
- 抓取器默认使用 `headless=True`。如需调试浏览器，可在 `scrape_jobs.py` 中设置 `headless=False`。
- Session cookies 会定期过期。删除 `cookies.json` 后重新运行即可重新认证。

## License

MIT
