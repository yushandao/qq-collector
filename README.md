# QQ Collector

基于 **NapCatQQ + Playwright** 的腾讯文档收集表自动填写工具。

## 1. 项目功能

- 监听 NapCatQQ / OneBot v11 的群消息
- 自动提取群消息中的腾讯文档收集表链接
- 自动打开表单页面
- 自动识别并填写：
  - 姓名
  - 学号
- 支持三种运行模式：
  - `open_only`：只打开链接，不填写
  - `fill_only`：自动填写，但不提交
  - `fill_and_submit`：自动填写并提交
- 支持浏览器登录态持久化
- 支持已处理链接去重
- 支持日志记录与失败截图

---

## 2. 适用场景

适合以下场景：

- QQ 群中经常发布腾讯文档收集表
- 表单结构较简单，主要是文本输入
- 需要自动填写固定个人信息
- 需要尽快完成表单填写或提交

当前版本主要适配：

- 腾讯文档收集表
- 包含“姓名”“学号”这类文本输入字段的表单

---

## 3. 项目结构

```text
QQ_Collector/
├─ .gitignore
├─ README.md
├─ requirements.txt
├─ app.py
├─ config.py
├─ dedup_store.py
├─ form_handler.py
├─ logger.py
├─ main.py
├─ models.py
├─ parser.py
└─ ws_client.py
```

文件说明：

- `main.py`：程序入口
- `app.py`：任务调度与主流程控制
- `config.py`：项目配置
- `ws_client.py`：NapCat WebSocket 客户端
- `parser.py`：群消息解析与链接提取
- `form_handler.py`：腾讯文档表单自动化处理
- `dedup_store.py`：已处理链接去重
- `models.py`：数据结构定义
- `logger.py`：日志初始化

运行时会自动生成以下目录：

- `logs/`
- `screenshots/`
- `profiles/`
- `state/`

---

## 4. 运行环境

建议环境：

- Windows 10 / 11
- Python 3.11 及以上
- 已安装并配置 NapCatQQ
- 已在 NapCatQQ 中启用 WebSocket 服务端
- 已安装 Playwright Chromium 浏览器

---

## 5. 环境安装步骤

### 5.1 克隆项目

```powershell
git clone https://github.com/你的用户名/qq-collector.git
cd qq-collector
```

### 5.2 创建虚拟环境

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### 5.3 安装依赖

```powershell
python -m pip install -r requirements.txt
```

### 5.4 安装 Playwright 浏览器

```powershell
python -m playwright install chromium
```

---

## 6. NapCatQQ 配置

在 NapCat WebUI 中创建 **WebSocket 服务端**，建议配置如下：

- Host：`127.0.0.1`
- Port：`3001`

对应项目中的配置为：

```python
WS_URL = "ws://127.0.0.1:3001/"
```

如需监听自己发送的群消息，请在 NapCat 侧确保相关 self-message 上报已开启。

---

## 7. 项目配置

请修改 `config.py` 中的关键配置项：

### 7.1 WebSocket 配置

```python
WS_URL = "ws://127.0.0.1:3001/"
WS_TOKEN = ""
```

### 7.2 运行模式

```python
RUN_MODE = "fill_only"
```

可选值：

- `open_only`
- `fill_only`
- `fill_and_submit`

### 7.3 个人信息

```python
USER_NAME = "你的姓名"
USER_STUDENT_ID = "你的学号"
```

### 7.4 监听群配置

```python
LISTEN_GROUP_IDS = set()
```

说明：

- 留空：监听所有群，适合测试
- 非空：只监听指定群号，适合正式使用

例如：

```python
LISTEN_GROUP_IDS = {123456789}
```

### 7.5 浏览器配置

```python
HEADLESS = False
USE_PERSISTENT_BROWSER_PROFILE = True
```

建议：

- 调试时：`HEADLESS = False`
- 需要保留腾讯文档登录态：`USE_PERSISTENT_BROWSER_PROFILE = True`

---

## 8. 运行项目与使用建议

### 8.1 运行项目

```powershell
python main.py
```

### 8.2 首次使用注意事项

程序启动后会弹出一个浏览器窗口。
**第一次使用时，需要先在这个弹出的空白浏览器中手动登录腾讯文档。**

建议操作如下：

1. 运行 `python main.py`
2. 等待浏览器窗口弹出
3. 在这个浏览器里打开腾讯文档并完成登录
4. 登录成功后保持该浏览器不要关闭
5. 再开始往测试群发送腾讯文档收集表链接进行测试

### 8.3 使用建议

建议首次测试时使用以下配置：

```python
RUN_MODE = "fill_only"
HEADLESS = False
LISTEN_GROUP_IDS = set()
```

这样可以先验证：

- 是否正确接收到群消息
- 是否正确提取腾讯文档链接
- 是否正确打开表单
- 是否正确识别并填写“姓名”“学号”

确认填写逻辑无误后，再切换为：

```python
RUN_MODE = "fill_and_submit"
```

### 8.4 其他建议

- 优先使用测试群进行验证
- 优先使用非自己创建的表单进行测试
- 如果重复测试同一链接，需要注意本地去重和腾讯文档服务端状态可能会影响结果
