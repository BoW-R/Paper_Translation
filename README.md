# 📖 Translation - 论文 PDF 智能翻译工具

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.43-red)](https://streamlit.io/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

![系统](doc/系统.png)

## 🎯 项目概述

**Translation** 是一个功能强大的学术 PDF 翻译工具，专为科研工作者设计。集成多个主流翻译引擎（OpenAI、通义、有道、DeepL、Google等），支持原排版还原、术语自定义、API 限流保护、公式识别保护等高级功能。

### 核心优势

✅ **多引擎支持** - 一键切换翻译服务，支持自定义 HTTP 接口  
✅ **排版还原** - 翻译后 PDF 保持原始布局和格式  
✅ **术语定制** - JSON/CSV 格式的术语表自动映射  
✅ **限流保护** - 智能重试、指数退避、API 频率限制自动恢复  
✅ **公式识别** - 自动保护数学公式和符号不被翻译  
✅ **字体适配** - 自动检测系统字体，支持自定义 CJK 字体  
✅ **友好UI** - 基于 Streamlit 的可视化界面，拖拽上传、实时进度反馈  
✅ **高度可扩展** - 模块化设计，易于集成第三方接口  

---

## 📦 功能详解

### 1. 多翻译引擎支持

| 引擎 | 特点 | 适用场景 |
|------|------|--------|
| **OpenAI (GPT-4/3.5)** | 翻译质量最高，支持复杂逻辑 | 高精度需求、学术翻译 |
| **通义 (Tongyi)** | 成本较低，可本地部署 | 快速批量翻译 |
| **有道 (Youdao)** | 对中文优化，响应快 | 中文内容优先 |
| **DeepL** | 欧洲语言强，质量稳定 | 多语言翻译 |
| **Google Translate** | 多语言支持，覆盖广 | 广泛语言需求 |
| **自定义 HTTP** | 接入任何 REST API | 私有部署服务 |

### 2. 智能排版还原

- ✓ 自动提取 PDF 文本块的位置信息（bbox）
- ✓ 白色覆盖原文，精确放置译文
- ✓ 保留字体大小自适应
- ✓ 维持原始页面尺寸和边距

### 3. 术语自定义

**JSON 格式：**
```json
{
  "massive MIMO": "大规模MIMO",
  "machine learning": "机器学习",
  "deep neural network": "深度神经网络"
}
```



**CSV 格式（source,target）：**
```csv
source,target
massive MIMO,大规模MIMO
machine learning,机器学习
```

### 4. API 限流防护

- 遇到频率限制时，自动以指数退避策略重试
- 有道 API 411 错误自动处理（最多 5 次，延迟递增）
- 其他 API 错误按配置重试次数处理

### 5. 公式智能识别

自动识别纯公式（跳过翻译）��
- 纯数学表达式：`x = y + z`
- 方程组：`(1)`、`(2.1)`
- 含量变量公式

混合内容（文字+公式，翻译文字部分）：
```
The efficiency is defined as η = P_out/P_in, where P_out is output power.
↓ 翻译为 ↓
效率定义为 η = P_out/P_in，其中 P_out 是输出功率。
```

### 6. CJK 字体自适应

- 自动检测系统中的中文字体（SimHei、SimSun、微软雅黑、PingFang、Noto Sans CJK 等）
- 支持自定义 TTF/TTC 字体路径
- 未找到时使用 PyMuPDF 内置字体保底

---

## 🔧 环境与依赖

### 系统要求

- **操作系统**：Windows、macOS、Linux
- **Python 版本**：3.8+
- **推荐内存**：4GB+（处理大型 PDF 时）

### 主要依赖

```
streamlit==1.43.2           # Web UI 框架
pymupdf==1.25.3             # PDF 解析与渲染
openai==1.66.3              # OpenAI API 客户端
requests==2.32.3            # HTTP 请求
python-dotenv==1.0.1        # 环境变量管理
pydantic==2.10.6            # 数据验证
pandas==2.2.3               # 数据处理（CSV 术语表）
```

---

## 🚀 安装与运行

### 步骤 1：克隆仓库

```bash
git clone https://github.com/BoW-R/Translation.git
cd Translation
```

### 步骤 2：创建虚拟环境

```bash
# macOS / Linux
python3 -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

### 步骤 3：安装依赖

```bash
pip install -r requirements.txt
```

### 步骤 4：配置环境变量

**编辑 `.env` 文件：**

```ini
# ===== 翻译服务 API Key =====
OPENAI_API_KEY=sk-...
DEEPL_API_KEY=...
GOOGLE_TRANSLATE_API_KEY=...
TONGYI_API_BASE_URL=...
TONGYI_API_KEY=...
YOUDAO_APP_KEY=...
YOUDAO_APP_SECRET=...
CUSTOM_MT_API_KEY=...

# ===== 运行时设置 =====
REQUEST_TIMEOUT_SECONDS=120        # 请求超时
TRANSLATE_RETRY_ATTEMPTS=3         # 重试次数
TRANSLATE_RETRY_BACKOFF_SECONDS=1.2  # 退避倍数

# ===== CJK 字体（可选，留空自动检测）=====
# Windows 示例
DEFAULT_CJK_FONT_PATH=C:\Windows\Fonts\simhei.ttf
# macOS 示例
DEFAULT_CJK_FONT_PATH=/System/Library/Fonts/PingFang.ttc
# Linux 示例
DEFAULT_CJK_FONT_PATH=/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc
```

### 步骤 5：启动应用

```bash
streamlit run app.py
```

应用会在浏览器自动打开 `http://localhost:8501`

---

## 💡 使用指南

### Web UI 操作流程

1. **上传 PDF**：拖拽或点击上传待翻译的 PDF 文件
2. **设置参数**：
   - 源语言代码（如 `EN`）
   - 目标语言代码（如 `ZH`）
   - 选择翻译引擎
   - 调整温度（0.0 = 确定性，1.0 = 创意性）
3. **高级选项**（点击展开）：
   - ☐ 跳过参考文献风格块
   - ☐ 跳过公式风格块
   - 最小翻译文本长度（过滤过短的块）
   - 中文字体路径（可选）
4. **导入术语表**：
   - JSON 格式：直接粘贴
   - CSV 格式：上传文件
5. **开始翻译**：点击「开始翻译并导出 PDF」按钮
6. **下载结果**：翻译完成后下载翻译后的 PDF

### 参数详解

| 参数         | 类型   | 默认值 | 说明                       |
| ------------ | ------ | ------ | -------------------------- |
| 源语言代码   | 文本   | EN     | ISO 639-1 语言代码         |
| 目标语言代码 | 文本   | ZH     | ISO 639-1 语言代码         |
| 翻译引擎     | 选项   | 第一个 | 可选的翻译服务             |
| 温度         | 滑块   | 0.0    | 0.0-1.0，越高越有创意      |
| 跳过参考文献 | 复选框 | ✓      | 跳过 [1]、References 等    |
| 跳过公式     | 复选框 | ✓      | 跳过纯数学表达式           |
| 最小文本长度 | 数字   | 2      | 少于此长度的块不翻译       |
| 字体路径     | 文本   | 空     | CJK 字体位置，自动检测优先 |

### 翻译结果查看

翻译完成后，UI 展示：
- ✅ 翻译状态和统计数据
- 📊 总文本块、已翻译、跳过、缓存命中数量
- 📋 部分翻译结果预览（前 20 项）

---

## 🐛 常见问题与解决方案

### Q1：输出 PDF 中文乱码或显示方块？

**原因**：缺少合适的 CJK 字体支持

**解决方案**：

1. **自动检测**（推荐）：留空字体路径，程序自动适配
2. **手动指定**：在 UI 或 `.env` 中填入字体路径
3. **获取字体**：
   - [Google Fonts: Noto Sans CJK](https://github.com/notofonts/noto-cjk)
   - Windows：`C:\Windows\Fonts\` 中的系统字体
   - macOS：`/System/Library/Fonts/` 或 `/Library/Fonts/`
   - Linux：`/usr/share/fonts/`

### Q2：频繁报"有道 API 限流(411)"错误？

**原因**：API 请求超过频率限制

**解决方案**：
- 程序已内置自动重试（指数退避，最多 5 次）
- 等待程序自动恢复即可（延迟从 60 秒开始，递增倍增）
- 如频繁发生，考虑升级 API 套餐

### Q3：某些段落无法翻译？

**原因**：
1. 段落被识别为纯公式/参考文献
2. 段落长度 < 最小翻译文本长度

**解决方案**：
- 取消勾选"跳过公式风格块"重试
- 降低"最小翻译文本长度"值
- 检查 PDF 提取质量（某些扫描件可能无法正确识别）

### Q4：API 配额用尽如何处理？

**解决方案**：
- 切换至另一个配置的翻译引擎
- 申请新的 API Key
- 使用本地化部署的模型（如本地 Ollama + 通义）

### Q5：如何加快翻译速度？

**建议**：
- 启用"跳过参考文献"和"跳过公式"减少翻译块数
- 选择速度快的引擎（如有道）而非高质量引擎（如 OpenAI）
- 增加"最小翻译文本长度"过滤无用短句
- 使用更高效的 API 套餐或本地模型

### Q6：支持批量翻译多个 PDF 吗？

**支持**：可通过编写 Python 脚本调用核心函数：

```python
from app.service import translate_pdf_preserve_layout
from app.engines import load_engine_configs
from app.models import TranslationRequest

engine_configs = load_engine_configs()
engine_cfg = engine_configs['openai']

for pdf_file in pdf_list:
    req = TranslationRequest(
        source_lang="EN",
        target_lang="ZH",
        engine="openai",
        glossary={...},
    )
    translate_pdf_preserve_layout(pdf_file, req, engine_cfg)
```

---

## 📐 配置详解

### `engines.json` 结构

```json
{
  "engines": [
    {
      "engine_id": "openai",
      "display_name": "OpenAI GPT-4",
      "provider": "openai",
      "base_url": "https://api.openai.com/v1",
      "model": "gpt-4",
      "api_key_env": "OPENAI_API_KEY"
    },
    {
      "_comment": "Google 翻译引擎示例（v2）。通常只需 api_key_env。",
      "engine_id": "google_mt",
      "display_name": "Google 翻译引擎",
      "provider": "google",
      "api_key_env": "GOOGLE_TRANSLATE_API_KEY"
    },
    {
      "_comment": "自定义 HTTP 引擎示例。接口返回 JSON 需包含 translated_text 或 translation 或 text 之一。",
      "engine_id": "custom_http_mt",
      "display_name": "自定义HTTP翻译引擎",
      "provider": "custom_http",
      "endpoint": "https://example.com/v1/translate",
      "api_key_env": "CUSTOM_MT_API_KEY",
      "auth_header": "Authorization",
      "auth_prefix": "Bearer ",
      "source_lang_field": "source_lang",
      "target_lang_field": "target_lang",
      "text_field": "text",
      "temperature_field": "temperature"
    }
  ]
}
```

### 添加自定义翻译引擎

**示例：添加 Ollama 本地模型**

```json
{
  "engine_id": "ollama_local",
  "display_name": "Ollama 本地模型",
  "provider": "openai",
  "base_url": "http://localhost:11434/v1",
  "model": "mistral",
  "api_key_env": "OLLAMA_API_KEY"
}
```

---

## 🐳 Docker 部署

### 创建 Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY .env .env

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

### 构建与运行

```bash
docker build -t translation-tool .
docker run -p 8501:8501 -e OPENAI_API_KEY=sk-... translation-tool
```

---

## 🔐 安全建议

1. **不要将 API Key 提交到版本库**：使用 `.env` 文件并添加到 `.gitignore`
2. **定期轮换 API Key**：防止泄露后被滥用
3. **限制权限**：如果涉及私有文档，部署在内网或使用 VPN
4. **使用 HTTPS**：云端部署时启用 SSL 证书

---

## 🤝 开发与贡献

### 项目结构

```
Translation/
├── app.py                 # Streamlit 主应用
├── requirements.txt       # 依赖列表
├── engines.json          # 翻译引擎配置
├── .env                  # 环境变量
└── app/
    ├── __init__.py
    ├── config.py         # 配置加载
    ├── engines.py        # 引擎管理
    ├── models.py         # 数据模型
    ├── translator.py     # 翻译核心逻辑
    ├── pdf_layout.py     # PDF 解析与渲染
    └── service.py        # 业务服务层
```

### 扩展自定义引擎

在 `translator.py` 中添加新函数：

```python
def translate_with_custom_api(text: str, req: TranslationRequest, cfg: EngineConfig) -> str:
    # 实现你的翻译逻辑
    ...
    return translated_text
```

在 `translate_text()` 中添加分支处理。

---

## 📊 性能指标

| 指标          | 典型值                 |
| ------------- | ---------------------- |
| 单块翻译时间  | 0.5-2 秒（取决于引擎） |
| 单个 PDF 处理 | 1-5 分钟（50 块文本）  |
| 内存占用      | 200-500 MB             |
| 缓存命中率    | 5-20%（重复内容）      |

---

## 📚 参考资源

- [OpenAI API 文档](https://platform.openai.com/docs/)
- [PyMuPDF (fitz) 教程](https://pymupdf.readthedocs.io/)
- [Streamlit 官方文档](https://docs.streamlit.io/)
- [Google Fonts - Noto CJK](https://github.com/notofonts/noto-cjk)
- [ISO 639-1 语言代码](https://en.wikipedia.org/wiki/List_of_ISO_639-1_codes)

---

## 🐞 Bug 反馈与功能请求

欢迎提交 [Issues](https://github.com/BoW-R/Translation/issues) 和 [Pull Requests](https://github.com/BoW-R/Translation/pulls)！

### 反馈模板

个人邮箱:BoW_2004@163.com

```markdown
**问题描述**
简要描述问题

**重现步骤**
1. ...
2. ...
3. ...

**预期行为**
应该发生什么

**实际行为**
实际发生了什么

**日志/截图**
粘贴错误日志或截图

**环境信息**
- OS: 
- Python:
- 引擎:
```

---

## 📄 许可证

MIT License © 2024 BoW-R

---

## ✍️ 致谢

感谢所有贡献者和用户的支持与反馈！

**让学术翻译更简单高效。** 🌍📖
