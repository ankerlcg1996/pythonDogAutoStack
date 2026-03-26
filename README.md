# pythonDogStackAuto

面向 Windows 桌面自动化与视觉自动化的 Python 工程骨架。

当前工程的定位不是“单个一次性脚本”，而是一套可长期演进的自动化测试框架基础设施，重点覆盖：

- Windows 窗口与控件操作
- 基于截图的图像匹配
- 基于 OCR 的文字识别与模糊查找
- 后台优先的输入能力
- 流程编排、重试、上下文、线程管理
- 测试留证与调试输出

---

## 1. 框架目标

本项目主要用于各种 Windows 环境下的自动化流程测试，尤其适合：

- 封装 Chromium 内核浏览器的桌面自动化
- 无法稳定拿到控件树时的视觉自动化
- 图色 + OCR 混合识别驱动的业务流程
- 多任务并发执行的流程型自动化

核心原则：

- 业务逻辑和框架能力分离
- 工具层与流程层分离
- 每一步都能重试、校验、截图、留证
- 优先支持后台能力，减少对用户桌面的干扰

Wiki 文档入口：

- [docs/wiki/index.html](/D:/pythonProject/pythonDogStackAuto/docs/wiki/index.html)
- [docs/wiki/tools/index.html](/D:/pythonProject/pythonDogStackAuto/docs/wiki/tools/index.html)
- [docs/wiki/app/index.html](/D:/pythonProject/pythonDogStackAuto/docs/wiki/app/index.html)

---

## 2. 当前目录结构

```text
pythonDogStackAuto/
├── app/                    # 业务流程与业务脚本
│   ├── flows/
│   ├── scripts/
│   └── steps/
├── core/                   # 框架核心能力
│   ├── action/
│   ├── assertion/
│   ├── context/
│   ├── retry/
│   ├── screen/
│   ├── threading/
│   └── workflow/
├── docs/                   # 每次修改的变更记录
├── src/                    # 兼容入口
├── temp/                   # 测试输出、留证图、临时结果
├── tests/                  # 硬编码测试脚本与回归用例
└── tools/                  # 第三方库和系统能力的工程化封装
    ├── action/
    ├── assertion/
    ├── browser/
    ├── cache/
    ├── captcha/
    ├── clipboard/
    ├── config/
    ├── evidence/
    ├── image/
    ├── input/
    ├── logger/
    ├── matcher/
    ├── ocr/
    ├── process/
    ├── recorder/
    ├── resolution/
    ├── task/
    ├── uia/
    ├── vision/
    ├── waiter/
    ├── window/
    └── workflow/
```

---

## 3. 分层说明

### 3.1 `app`

只放业务代码，不放底层通用实现。

建议职责：

- `app/flows/`
  - 组装状态机流程
- `app/scripts/`
  - 复用型业务动作
- `app/steps/`
  - 当前兼容层，后续建议逐步迁移到 `scripts/` + `flows/`

### 3.2 `core`

只放框架通用能力，不直接写具体业务。

当前已经具备：

- `core/workflow`
  - 流程编排、流程模型、跳转控制
- `core/retry`
  - 重试策略与执行器
- `core/context`
  - 运行时上下文与共享存储
- `core/threading`
  - 多任务线程注册、暂停、恢复、停止
- `core/action`
  - 动作抽象入口
- `core/assertion`
  - 断言抽象入口
- `core/screen`
  - 截图抽象入口

### 3.3 `tools`

`tools/` 是当前项目最重要的能力层，负责把第三方库、Win32 能力、输入输出、截图、OCR、UIA 等能力封装成可复用 API。

---

## 4. tools 工具说明

下面是当前已经落地的工具层说明。

### 4.1 `tools.image`

职责：窗口截图、图像预处理、模板匹配。

当前主要能力：

- 指定 `hwnd` 截图
- 支持多种截图模式与自动回退
- 支持裁剪区域截图
- 支持截图保存为 BMP
- 使用 AirCV 做模板匹配
- 支持同分辨率 / 多分辨率找图
- 支持模板缩放范围与步长配置
- 支持二值化预处理
- 支持输出找图结果留证图

典型接口：

- `capture_window(...)`
- `capture_window_to_bmp(...)`
- `find_image_in_window(...)`
- `apply_binary_to_bgr(...)`

适用场景：

- 按图片定位按钮
- 多分辨率模板匹配
- 二值化后找图
- 输出带框的结果图

### 4.2 `tools.ocr`

职责：对窗口截图执行 OCR，并按文本进行模糊查找。

当前主要能力：

- RapidOCR 引擎封装
- 查找单个字符串
- 查找多个字符串
- `target_texts=None` 时返回所有 OCR 结果
- 文本模糊匹配
- OCR 结果结构化输出
- OCR 结果图输出
- 支持二值化预处理
- 支持 OCR 输入缩放比例
- 缩放后自动还原真实坐标

典型接口：

- `find_str(...)`
- `find_strAry(...)`
- `build_ocr_result_summary_lines(...)`
- `save_ocr_result_image(...)`

适用场景：

- 按文字定位按钮
- 文本模糊兜底识别
- 全量 OCR 结果提取
- 缩图加速 OCR 压测

### 4.3 `tools.window`

职责：基于 Win32 的窗口级操作。

当前主要能力：

- 按标题 / 类名查找窗口句柄
- 支持模糊匹配
- 支持递归子窗口
- 枚举全部窗口
- 枚举指定 PID 窗口
- 获取窗口矩形
- 判断窗口是否可视
- 最大化 / 最小化 / 恢复窗口
- 获取 / 设置窗口标题文本
- 获取 / 设置窗口 style
- 置顶 / 取消置顶
- 按控件 ID 找窗口
- 标记窗口位置，绘制闪烁边框

典型接口：

- `find_hwnd(...)`
- `find_windows(...)`
- `enum_windows(...)`
- `enum_windows_by_pid(...)`
- `get_window_rect(...)`
- `maximize_window(...)`
- `minimize_window(...)`
- `restore_window(...)`
- `set_topmost(...)`
- `unset_topmost(...)`
- `mark_window_position(...)`

适用场景：

- 找目标浏览器窗口
- 窗口调度
- 调试目标窗口位置
- 后台窗口管理

### 4.4 `tools.uia`

职责：基于 `uiautomation` 的控件级操作。

当前主要能力：

- 按名称、类名、AutomationId、ControlType 查控件
- 支持模糊匹配
- 获取控件矩形
- 判断控件可见性
- 获取 / 设置控件值
- 找控件对应的 `hwnd`
- 通过 UIA 控件继续调用窗口能力

典型接口：

- `find_control(...)`
- `find_controls(...)`
- `find_hwnd(...)`
- `get_value(...)`
- `set_value(...)`
- `get_control_rect(...)`

适用场景：

- 浏览器内嵌原生控件
- 标准 Win32 / UIA 控件
- 控件值读写

### 4.5 `tools.input`

职责：输入能力封装，优先后台，不抢鼠标。

当前主要能力：

- 发送文本
- 输入文本
- 单键输入
- 按下 / 释放按键
- 组合键输入
- `auto/background/foreground` 模式切换
- 后台优先使用 `PostMessage/SendMessage`
- 前台模式使用 `pydirectinput`

典型接口：

- `send_text(...)`
- `input_text(...)`
- `press_key(...)`
- `key_down(...)`
- `key_up(...)`
- `hotkey(...)`

设计约束：

- 默认 `auto` 优先后台
- 不默认抢前台焦点
- 不默认抢占用户鼠标

### 4.6 `tools.browser`

职责：浏览器启动与控制封装。

当前定位：

- 基于 DrissionPage 的浏览器能力适配层

适用场景：

- 浏览器会话管理
- 页面打开
- Web 自动化与桌面自动化混合场景

### 4.7 `tools.vision`

职责：视觉算法适配层。

当前定位：

- AirCV / OpenCV 的封装出口

当前项目里真正工程化落地的找图主入口已经更多沉淀在 `tools.image` 中，因此 `tools.vision` 更适合作为算法试验与兼容层。

### 4.8 `tools.workflow`

当前还是预留目录，尚未形成独立工具层实现。

建议后续作为：

- YAML 流程描述解析
- Step DSL 转换
- 可视化流程定义适配层

### 4.9 `tools.action`

职责：统一动作执行层，承接点击、拖拽、滚轮、聚焦等动作。

当前首版能力：

- 后台优先点击
- 前台移动 / 拖拽 / 滚轮
- 支持左键 / 右键 / 双击
- 支持简单重试与动作后校验回调

典型接口：

- `click_at(...)`
- `double_click_at(...)`
- `right_click_at(...)`
- `move_mouse_to(...)`
- `drag_to(...)`
- `scroll(...)`
- `focus_window(...)`

### 4.10 `tools.assertion`

职责：统一断言层，把“是否成功”从动作逻辑中拆出来。

当前首版能力：

- 图像存在 / 消失断言
- 文本存在 / 消失断言
- 窗口存在 / 可视断言
- 区域变化断言
- 指定坐标颜色断言

### 4.11 `tools.matcher`

职责：把 `tools.image` 和 `tools.ocr` 组合成更高层的识别策略。

当前首版能力：

- 纯图像定位
- 纯文本定位
- 全量 OCR 获取
- 图像失败后回退到 OCR
- OCR 失败后回退到图像

### 4.12 `tools.cache`

职责：缓存上次成功命中的区域和参数，用于加速下次识别。

当前首版能力：

- 通用 JSON 缓存
- 区域缓存
- 模板搜索缓存
- OCR 区域缓存

### 4.13 `tools.logger`

职责：统一日志输出层。

当前首版能力：

- 控制台日志
- 文件日志
- 结构化 JSON 事件写入
- 动作 / 识别 / 错误统一记录入口

### 4.14 `tools.evidence`

职责：统一留证层，组织截图、识别结果图和步骤痕迹。

当前首版能力：

- 窗口截图留证
- 找图结果图留证
- OCR 结果图留证
- 自动时间戳命名

### 4.15 `tools.config`

职责：统一配置管理。

当前首版能力：

- YAML 加载
- YAML 保存
- 深度合并
- 环境覆盖配置加载

### 4.16 `tools.resolution`

职责：统一 DPI、缩放和坐标映射适配。

当前首版能力：

- 系统分辨率获取
- 系统 / 窗口 DPI 获取
- 点位缩放与反缩放
- 矩形缩放
- 裁剪框适配

### 4.17 `tools.recorder`

职责：记录动作、输入、截图等事件，用于复盘和后续生成步骤草稿。

当前首版能力：

- 录制会话
- 鼠标事件记录
- 键盘事件记录
- 截图事件记录
- 导出 / 导入 JSON 会话
- 自动生成步骤草稿

### 4.18 `tools.process`

职责：统一进程管理层。

当前首版能力：

- 列出进程
- 按名称查进程
- 启动进程
- 结束进程
- 等待进程出现
- 通过 PID 反查窗口句柄

### 4.19 `tools.clipboard`

职责：统一剪贴板读写层。

当前首版能力：

- 设置文本
- 获取文本
- 清空剪贴板
- 从文件设置图片
- `Ctrl+V` 粘贴兜底

### 4.20 `tools.waiter`

职责：统一等待层，把各模块零散的轮询等待抽出来。

当前首版能力：

- 通用 `wait_until`
- 等待窗口可视
- 等待图像出现
- 等待文本出现
- 等待区域变化

### 4.21 `tools.task`

职责：统一任务生命周期封装，对接 `core.threading.TaskManager`。

当前首版能力：

- 创建任务
- 启动 / 暂停 / 恢复 / 停止任务
- 任务快照
- 任务状态结构化输出

---

## 5. tests 测试说明

当前 `tests/` 已经包含硬编码测试脚本，主要用于快速验证底层能力是否可用。

已落地测试方向包括：

- 指定窗口句柄找图
- 指定窗口句柄 OCR 找字
- OCR 二值化对比
- OCR 缩放比例对比

当前测试输出会写入：

- `temp/`

输出内容包括：

- 结果图
- 识别框
- 相似度信息
- OCR / 匹配摘要

---

## 6. 运行方式

业务入口：

```powershell
python app/main_flow.py
```

兼容入口：

```powershell
python src/main_flow.py
```

测试示例：

```powershell
python tests/test_aircv_match_hardcoded.py
python tests/test_ocr_find_hardcoded.py
```

---

## 7. 当前框架的优点

当前框架已经具备比较明确的演进方向，优点包括：

- 图像识别和 OCR 已经可用
- 已支持多分辨率模板匹配
- OCR 已支持模糊匹配
- OCR 已支持缩放和二值化优化
- 已具备窗口管理和 UIA 控件能力
- 已具备后台优先输入能力
- 已有基础线程与流程骨架
- 已形成硬编码测试与结果留证能力

---

## 8. 后续仍建议增强的方向

虽然上述 13 个工具层已经补齐首版，但从长期工程化角度，仍建议继续增强下面这些方向：

- `tools.action`
  - 增加后台拖拽、后台滚轮、动作前后自动留证、动作失败自动重试。
- `tools.assertion`
  - 增加颜色区域统计、窗口激活断言、图像变化比例断言。
- `tools.matcher`
  - 增加多模板并行策略、区域优先搜索、缓存命中回退策略。
- `tools.cache`
  - 增加过期策略、命中统计、按任务隔离缓存。
- `tools.logger`
  - 增加单任务日志文件、JSON 结构化落盘、按步骤编号追踪。
- `tools.evidence`
  - 增加动作前后成对截图、失败包导出、步骤摘要文件。
- `tools.config`
  - 增加 YAML Schema 校验、任务模板、环境分层配置。
- `tools.resolution`
  - 增加更细的窗口缩放感知和模板资源选择策略。
- `tools.recorder`
  - 增加全局鼠标键盘 Hook 录制和回放。
- `tools.process`
  - 增加进程树回收、命令行参数查询、异常进程清理。
- `tools.clipboard`
  - 增加图片读取和 HTML / 富文本剪贴板支持。
- `tools.waiter`
  - 增加等待图像消失、等待文本消失、等待颜色变化等常用条件。
- `tools.task`
  - 增加任务优先级、超时取消、任务队列和任务结果归档。

---

## 9. 建议的下一步增强顺序

如果按投入产出比排序，我建议优先做下面五个：

1. `tools.action`
2. `tools.assertion`
3. `tools.cache`
4. `tools.logger`
5. `tools.evidence`

原因很简单：

- 现在已经能“识别”
- 下一步最缺的是“稳定执行”和“可靠验证”

没有这五层，自动化脚本会越来越像一次性脚本，不像工程系统。

---

## 10. 当前结论

当前仓库已经不再只是一个空骨架，而是具备了真实可用的底层能力：

- 图像匹配
- OCR 查字
- 窗口管理
- UIA 控件能力
- 输入能力
- 流程骨架
- 测试留证

下一步的重点不再是“继续堆第三方库”，而是把这些能力组装成：

- 动作层
- 断言层
- 缓存层
- 日志层
- 证据层

这五层补齐后，整个项目才会从“能跑的自动化工具集合”变成“稳定的自动化测试框架”。
