window.DOCS_DATA = {
  tools: [
    {
      id: "image",
      title: "tools.image",
      summary: "窗口截图、图像预处理、模板匹配与结果图输出。",
      status: "stable",
      tags: ["截图", "模板匹配", "AirCV", "OpenCV"],
      notes: [
        "支持 hwnd 截图、区域裁剪、自动截图模式回退。",
        "支持二值化、模板缩放、多分辨率找图。",
        "适合按钮、图标、状态块、局部视觉验证。"
      ],
      apis: [
        {
          name: "capture_window",
          signature: "capture_window(hwnd, mode=None, x1=None, y1=None, x2=None, y2=None, ...)",
          summary: "抓取窗口或窗口局部区域，返回内存截图对象。",
          returns: "CaptureFrame",
          example: "from tools.image import capture_window\nframe = capture_window(hwnd=8917024, client_area_only=False)"
        },
        {
          name: "capture_window_to_bmp",
          signature: "capture_window_to_bmp(hwnd, output_path, ...)",
          summary: "把窗口截图直接保存为 BMP 文件。",
          returns: "Path",
          example: "capture_window_to_bmp(hwnd=8917024, output_path='temp/capture.bmp')"
        },
        {
          name: "find_image_in_window",
          signature: "find_image_in_window(hwnd, template_path, similarity=0.7, search_mode='multi_resolution', ...)",
          summary: "在窗口截图中查找模板图，返回命中位置与置信度。",
          returns: "ImageMatchResult",
          example: "result = find_image_in_window(hwnd=8917024, template_path=r'tests/image/target.png')"
        },
        {
          name: "apply_binary_to_bgr",
          signature: "apply_binary_to_bgr(image, binary_mode=None, binary_threshold=127, ...)",
          summary: "对 BGR 图执行固定/自适应/智能二值化预处理。",
          returns: "numpy.ndarray",
          example: "binary = apply_binary_to_bgr(image, binary_mode='smart')"
        }
      ]
    },
    {
      id: "ocr",
      title: "tools.ocr",
      summary: "窗口 OCR、文本模糊匹配、结果坐标还原与留证图输出。",
      status: "stable",
      tags: ["OCR", "RapidOCR", "文本定位", "缩放"],
      notes: [
        "支持单文本查找、数组查找、全部 OCR 结果回传。",
        "支持 resize_scale 与 binary_mode 组合优化。",
        "缩放后的识别框会自动还原到原始截图坐标。"
      ],
      apis: [
        {
          name: "find_str",
          signature: "find_str(hwnd, target_text, similarity=0.6, resize_scale=1.0, binary_mode=None, ...)",
          summary: "查找单个目标文本，并返回最佳命中结果。",
          returns: "OCRSearchResult",
          example: "single = find_str(hwnd=8917024, target_text='结束游戏', resize_scale=0.5)"
        },
        {
          name: "find_strAry",
          signature: "find_strAry(hwnd, target_texts=None, similarity=0.6, resize_scale=1.0, binary_mode=None, ...)",
          summary: "查找多个文本，或在 target_texts=None 时返回全量 OCR 结果。",
          returns: "OCRSearchResult",
          example: "all_text = find_strAry(hwnd=8917024, target_texts=None, resize_scale=0.5)"
        },
        {
          name: "save_ocr_result_image",
          signature: "save_ocr_result_image(frame, result, output_path, base_bgr_image=None)",
          summary: "绘制 OCR 结果留证图，可直接输出缩放/二值化后的识别底图。",
          returns: "Path",
          example: "save_ocr_result_image(frame=frame, result=result, output_path='temp/ocr.png')"
        }
      ]
    },
    {
      id: "window",
      title: "tools.window",
      summary: "Win32 窗口枚举、句柄查找、矩形、置顶、显隐和高亮标注。",
      status: "stable",
      tags: ["Win32", "窗口", "句柄", "后台"],
      notes: [
        "支持标题/类名模糊匹配与递归子窗口查找。",
        "适合作为视觉自动化的窗口调度层。"
      ],
      apis: [
        {
          name: "find_hwnd",
          signature: "find_hwnd(title=None, class_name=None, fuzzy=False, include_children=False, ...)",
          summary: "按标题和类名查找窗口句柄。",
          returns: "int | None",
          example: "hwnd = find_hwnd(title='Edge', class_name='Chrome_WidgetWin_1', fuzzy=True)"
        },
        {
          name: "enum_windows",
          signature: "enum_windows(visible_only=False, enabled_only=False)",
          summary: "枚举系统窗口，返回窗口信息列表。",
          returns: "list[WindowInfo]",
          example: "windows = enum_windows(visible_only=True)"
        },
        {
          name: "mark_window_position",
          signature: "mark_window_position(hwnd, ...)",
          summary: "高亮窗口位置，便于人工调试。",
          returns: "Path | None",
          example: "mark_window_position(hwnd)"
        }
      ]
    },
    {
      id: "uia",
      title: "tools.uia",
      summary: "基于 uiautomation 的控件查找、值读写与控件矩形读取。",
      status: "stable",
      tags: ["UIA", "控件树", "AutomationId", "值读写"],
      notes: [
        "当纯视觉识别不稳定时，可作为控件级兜底。",
        "支持名称、类名、AutomationId、ControlType 查找。"
      ],
      apis: [
        {
          name: "find_control",
          signature: "find_control(name=None, class_name=None, automation_id=None, control_type=None, fuzzy=False, ...)",
          summary: "查找首个匹配控件。",
          returns: "UIAControlInfo | None",
          example: "control = UIAutomationTool().find_control(name='设置', fuzzy=True)"
        },
        {
          name: "find_controls",
          signature: "find_controls(name=None, class_name=None, automation_id=None, control_type=None, ...)",
          summary: "查找全部匹配控件。",
          returns: "list[UIAControlInfo]",
          example: "controls = UIAutomationTool().find_controls(control_type='Button')"
        },
        {
          name: "get_value / set_value",
          signature: "get_value(control) / set_value(control, value)",
          summary: "读取或设置 UIA 控件值。",
          returns: "str | bool",
          example: "uia.set_value(control, 'hello')"
        }
      ]
    },
    {
      id: "input",
      title: "tools.input",
      summary: "后台优先的文本输入、按键和组合键封装。",
      status: "stable",
      tags: ["输入", "后台", "pydirectinput", "PostMessage"],
      notes: [
        "mode=auto 时优先后台模式，不抢占用户鼠标。",
        "后台模式走窗口消息，前台模式走 pydirectinput。"
      ],
      apis: [
        {
          name: "send_text / input_text",
          signature: "send_text(hwnd, text, mode='auto', ...) / input_text(hwnd, text, mode='auto', ...)",
          summary: "向目标窗口发送文本。",
          returns: "InputActionResult",
          example: "send_text(hwnd=8917024, text='测试文本', mode='auto')"
        },
        {
          name: "press_key / hotkey",
          signature: "press_key(hwnd, key, mode='auto', ...) / hotkey(hwnd, keys, mode='auto', ...)",
          summary: "发送单键或组合键。",
          returns: "InputActionResult",
          example: "hotkey(hwnd=8917024, keys=['ctrl', 'a'], mode='background')"
        }
      ]
    },
    {
      id: "action",
      title: "tools.action",
      summary: "统一动作执行层，负责点击、双击、右键、拖拽、滚轮和聚焦。",
      status: "preview",
      tags: ["动作", "点击", "拖拽", "前后台"],
      notes: [
        "点击类动作支持后台优先模式。",
        "拖拽、滚轮当前主要走前台模式。"
      ],
      apis: [
        {
          name: "click_at",
          signature: "click_at(x, y, hwnd=None, button='left', repeat=1, mode='auto', ...)",
          summary: "按坐标点击，支持后台优先和动作校验回调。",
          returns: "ActionExecutionResult",
          example: "click_at(x=100, y=200, hwnd=8917024, mode='auto')"
        },
        {
          name: "drag_to / scroll / focus_window",
          signature: "drag_to(start_x, start_y, end_x, end_y, ...) / scroll(clicks) / focus_window(hwnd)",
          summary: "拖拽、滚轮和窗口聚焦。",
          returns: "ActionExecutionResult | bool",
          example: "drag_to(start_x=100, start_y=200, end_x=300, end_y=400)"
        }
      ]
    },
    {
      id: "assertion",
      title: "tools.assertion",
      summary: "统一断言层，负责验证图像、文本、窗口、区域变化和颜色状态。",
      status: "preview",
      tags: ["断言", "校验", "OCR", "图像"],
      notes: [
        "自动化步骤必须做动作后校验，这层专门负责判断是否成功。",
        "支持正向存在断言和消失断言。"
      ],
      apis: [
        {
          name: "assert_image_exists / assert_image_disappears",
          signature: "assert_image_exists(...) / assert_image_disappears(...)",
          summary: "断言模板图存在或消失。",
          returns: "AssertionCheckResult",
          example: "AssertionTool().assert_image_exists(hwnd=8917024, template_path='target.png')"
        },
        {
          name: "assert_text_exists / assert_text_disappears",
          signature: "assert_text_exists(hwnd, target_text, ...) / assert_text_disappears(...)",
          summary: "断言 OCR 文本存在或消失。",
          returns: "AssertionCheckResult",
          example: "AssertionTool().assert_text_exists(hwnd=8917024, target_text='结束游戏')"
        }
      ]
    },
    {
      id: "matcher",
      title: "tools.matcher",
      summary: "高层识别策略层，组合 image 与 ocr 两条识别链路。",
      status: "preview",
      tags: ["组合匹配", "回退", "图像+OCR"],
      notes: [
        "适合做一条步骤里的识别策略编排。",
        "统一返回候选对象，便于动作层消费。"
      ],
      apis: [
        {
          name: "find_by_image / find_by_text / find_all_text",
          signature: "find_by_image(...) / find_by_text(target_text, ...) / find_all_text(...)",
          summary: "分别走图像识别、OCR 识别、全量 OCR。",
          returns: "MatchCandidate",
          example: "MatcherTool().find_by_text(hwnd=8917024, target_text='结束游戏', resize_scale=0.5)"
        },
        {
          name: "find_by_image_then_text / find_by_text_then_image",
          signature: "find_by_image_then_text(template_path, target_text, ...) / find_by_text_then_image(target_text, template_path, ...)",
          summary: "组合回退查找策略。",
          returns: "MatchCandidate",
          example: "matcher.find_by_image_then_text(template_path='a.png', target_text='确定', image_kwargs={}, text_kwargs={})"
        }
      ]
    },
    {
      id: "cache",
      title: "tools.cache",
      summary: "区域、模板、OCR 参数和通用键值缓存。",
      status: "preview",
      tags: ["缓存", "加速", "区域复用"],
      notes: [
        "默认存储到 temp/cache 下的 JSON 文件。",
        "可显著减少重复全屏查找。"
      ],
      apis: [
        {
          name: "ToolCache.get / set / delete / clear",
          signature: "ToolCache().get(namespace, key, default=None) / set(...) / delete(...) / clear(...)",
          summary: "通用 JSON 缓存能力。",
          returns: "Any",
          example: "ToolCache().set('demo', 'last_hwnd', 8917024)"
        },
        {
          name: "RegionCache / TemplateSearchCache / OCRRegionCache",
          signature: "RegionCache.get_region / set_region / TemplateSearchCache.get / set / OCRRegionCache.get / set",
          summary: "缓存识别区域和成功参数。",
          returns: "dict | None",
          example: "RegionCache(ToolCache()).set_region('login_button', (100, 200, 300, 260), hwnd=8917024)"
        }
      ]
    },
    {
      id: "captcha",
      title: "tools.captcha",
      summary: "基于 ddddocr 的验证码识别与滑块匹配工具层。",
      status: "preview",
      tags: ["验证码", "ddddocr", "滑块", "局部截图"],
      notes: [
        "和 tools.ocr 分层独立，专门处理验证码而不是页面普通文本。",
        "支持字节流、文件、窗口局部截图识别。",
        "支持滑块验证码 target/background 匹配。"
      ],
      apis: [
        {
          name: "classify_captcha / classify_captcha_file / classify_captcha_window",
          signature: "classify_captcha(image_bytes) / classify_captcha_file(image_path) / classify_captcha_window(hwnd, x1=None, y1=None, x2=None, y2=None, ...)",
          summary: "识别普通验证码文本。",
          returns: "CaptchaResult",
          example: "result = classify_captcha_window(hwnd=8917024, x1=100, y1=200, x2=260, y2=260)"
        },
        {
          name: "match_slide_captcha",
          signature: "match_slide_captcha(target_bytes, background_bytes, simple_target=False)",
          summary: "执行滑块验证码缺口匹配。",
          returns: "SlideMatchResult",
          example: "slide = match_slide_captcha(target_bytes=piece, background_bytes=background)"
        },
        {
          name: "DDDDOCRTool",
          signature: "DDDDOCRTool(beta=False, show_ad=False)",
          summary: "ddddocr 的工程化工具封装对象。",
          returns: "DDDDOCRTool",
          example: "tool = DDDDOCRTool(); result = tool.classify_file('temp/captcha.png')"
        }
      ]
    },
    {
      id: "logger",
      title: "tools.logger",
      summary: "统一日志、结构化事件和工具层日志文件输出。",
      status: "preview",
      tags: ["日志", "结构化", "文件"],
      notes: [
        "默认日志目录在 temp/logs。",
        "既支持普通 logger，也支持写结构化 JSONL 事件。"
      ],
      apis: [
        {
          name: "get_logger",
          signature: "get_logger(name, file_name=None, level=logging.INFO)",
          summary: "创建控制台 + 文件双输出 logger。",
          returns: "logging.Logger",
          example: "logger = LoggerTool().get_logger('demo', file_name='demo.log')"
        },
        {
          name: "write_structured_event / log_action / log_match / log_error",
          signature: "write_structured_event(file_name, event) / log_action(...) / log_match(...) / log_error(...)",
          summary: "写结构化日志并包装常见日志场景。",
          returns: "Path | None",
          example: "LoggerTool().write_structured_event('events.jsonl', {'action': 'click'})"
        }
      ]
    },
    {
      id: "evidence",
      title: "tools.evidence",
      summary: "统一留证路径生成、截图保存与找图/OCR 结果图输出。",
      status: "preview",
      tags: ["留证", "截图", "结果图"],
      notes: [
        "默认输出到 temp/evidence。",
        "自动生成带时间戳的文件名。"
      ],
      apis: [
        {
          name: "build_path / save_capture",
          signature: "build_path(category, name, suffix='.png') / save_capture(hwnd, name, mode=None, ...)",
          summary: "生成留证路径并保存窗口截图。",
          returns: "Path",
          example: "EvidenceTool().save_capture(hwnd=8917024, name='before_click')"
        },
        {
          name: "save_image_match / save_ocr_match",
          signature: "save_image_match(name, ...) / save_ocr_match(name, target_text=None, target_texts=None, ...)",
          summary: "执行识别并输出带框结果图。",
          returns: "tuple[Result, Path]",
          example: "result, path = EvidenceTool().save_ocr_match(name='find_end_game', hwnd=8917024, target_text='结束游戏')"
        }
      ]
    },
    {
      id: "config",
      title: "tools.config",
      summary: "YAML 配置加载、保存、深度合并与按环境覆盖。",
      status: "preview",
      tags: ["配置", "YAML", "环境"],
      notes: [
        "适合任务参数、重试参数、OCR 参数和环境配置集中管理。",
        "支持基础配置加环境覆盖。"
      ],
      apis: [
        {
          name: "load_yaml / save_yaml / deep_merge / load_env_config",
          signature: "load_yaml(path) / save_yaml(path, data) / deep_merge(base, override) / load_env_config(base_path, env=None)",
          summary: "配置读写、合并与环境覆盖。",
          returns: "dict[str, Any] | Path",
          example: "config = ConfigTool().load_env_config('config/app.yaml', env='dev')"
        }
      ]
    },
    {
      id: "resolution",
      title: "tools.resolution",
      summary: "DPI、分辨率、缩放因子和坐标映射工具。",
      status: "preview",
      tags: ["DPI", "分辨率", "坐标换算"],
      notes: [
        "适合多分辨率、多 DPI 机器上的坐标与区域适配。"
      ],
      apis: [
        {
          name: "get_resolution_info",
          signature: "get_resolution_info(hwnd=None)",
          summary: "读取系统或窗口的分辨率与 DPI 信息。",
          returns: "ResolutionInfo",
          example: "info = ResolutionTool().get_resolution_info()"
        },
        {
          name: "scale_point / unscale_point / scale_rect / adapt_crop_box",
          signature: "scale_point(point, scale_x, scale_y=None) / unscale_point(...) / scale_rect(...) / adapt_crop_box(...)",
          summary: "按缩放因子映射点、矩形和裁剪区域。",
          returns: "tuple",
          example: "scaled = ResolutionTool().scale_point((100, 200), 0.5)"
        }
      ]
    },
    {
      id: "recorder",
      title: "tools.recorder",
      summary: "轻量操作录制、事件存盘与步骤草稿生成。",
      status: "preview",
      tags: ["录制", "回放草稿", "事件"],
      notes: [
        "当前是会话级记录器，不是全局输入 Hook。",
        "适合把调试过程沉淀成步骤草稿。"
      ],
      apis: [
        {
          name: "start_session / record_mouse_event / record_key_event / record_capture_event",
          signature: "start_session(name) / record_mouse_event(...) / record_key_event(...) / record_capture_event(...)",
          summary: "创建会话并记录事件。",
          returns: "RecorderSession | None",
          example: "session = RecorderTool().start_session('demo')"
        },
        {
          name: "save_session / load_session / generate_step_draft",
          signature: "save_session(session, path) / load_session(path) / generate_step_draft(session)",
          summary: "存盘、载入并生成步骤草稿。",
          returns: "Path | RecorderSession | list[str]",
          example: "steps = RecorderTool().generate_step_draft(session)"
        }
      ]
    },
    {
      id: "process",
      title: "tools.process",
      summary: "进程查找、启动、关闭、等待和 PID 反查窗口。",
      status: "preview",
      tags: ["进程", "PID", "tasklist", "taskkill"],
      notes: [
        "当前实现基于 Windows tasklist/taskkill 命令。",
        "适合启动浏览器、清理残留进程、做 PID -> hwnd 绑定。"
      ],
      apis: [
        {
          name: "list_processes / find_processes",
          signature: "list_processes(name=None) / find_processes(name)",
          summary: "枚举或按名称过滤进程。",
          returns: "list[ProcessInfo]",
          example: "processes = ProcessTool().find_processes('chrome')"
        },
        {
          name: "start_process / terminate_process / wait_for_process / get_process_window_hwnds",
          signature: "start_process(command, cwd=None, shell=False) / terminate_process(pid, force=False) / wait_for_process(...) / get_process_window_hwnds(pid)",
          summary: "控制进程并反查窗口。",
          returns: "ProcessLaunchResult | bool | ProcessInfo | list[int]",
          example: "launch = ProcessTool().start_process(['notepad.exe'])"
        }
      ]
    },
    {
      id: "clipboard",
      title: "tools.clipboard",
      summary: "剪贴板文本、图片与 Ctrl+V 粘贴兜底能力。",
      status: "preview",
      tags: ["剪贴板", "粘贴", "兜底输入"],
      notes: [
        "桌面自动化里，剪贴板是输入失败后的稳定兜底方案。"
      ],
      apis: [
        {
          name: "clear / set_text / get_text / set_image_from_file / paste_text",
          signature: "clear() / set_text(text) / get_text() / set_image_from_file(path) / paste_text(hwnd=None, mode='auto')",
          summary: "文本、图片剪贴板和粘贴动作。",
          returns: "str | bool | None",
          example: "ClipboardTool().set_text('hello')"
        }
      ]
    },
    {
      id: "waiter",
      title: "tools.waiter",
      summary: "统一等待与轮询层，包装窗口、图像、文本和区域变化等待。",
      status: "preview",
      tags: ["等待", "轮询", "超时"],
      notes: [
        "适合替代散落在脚本里的 while/sleep。"
      ],
      apis: [
        {
          name: "wait_until",
          signature: "wait_until(condition, predicate, timeout_s=5.0, interval_s=0.2)",
          summary: "通用等待入口。",
          returns: "WaitResult",
          example: "tool.wait_until('demo', lambda: (True, {'x': 1}, ''))"
        },
        {
          name: "wait_window_visible / wait_image_exists / wait_text_exists / wait_region_changed",
          signature: "wait_window_visible(hwnd, ...) / wait_image_exists(...) / wait_text_exists(...) / wait_region_changed(...)",
          summary: "等待窗口、图像、文本或区域变化。",
          returns: "WaitResult",
          example: "tool.wait_text_exists(hwnd=8917024, target_text='结束游戏', timeout_s=5.0)"
        }
      ]
    },
    {
      id: "task",
      title: "tools.task",
      summary: "任务生命周期、暂停/恢复/停止和任务快照工具层。",
      status: "preview",
      tags: ["任务", "线程", "调度"],
      notes: [
        "对现有 core.threading.TaskManager 做工具层封装。",
        "支持普通 callable 和 flow 风格 callable 两种任务函数。"
      ],
      apis: [
        {
          name: "create_task / start_task / pause_task / resume_task / stop_task / snapshot",
          signature: "create_task(name, target, args=(), kwargs=None, pass_runtime_objects=False) / start_task(name) / pause_task(name) / resume_task(name) / stop_task(name) / snapshot()",
          summary: "创建并控制任务生命周期。",
          returns: "threading.Thread | bool | list[TaskSnapshot]",
          example: "TaskTool().create_task('demo', target=lambda: print('run'))"
        }
      ]
    },
    {
      id: "browser",
      title: "tools.browser",
      summary: "基于 DrissionPage 的浏览器启动与会话适配层。",
      status: "incubating",
      tags: ["浏览器", "DrissionPage", "Web+桌面"],
      notes: [
        "当前更适合作为浏览器会话管理入口。",
        "后续适合补浏览器启动参数、profile 管理、页面句柄桥接。"
      ],
      apis: [
        {
          name: "BrowserLaunchConfig / DrissionPageBrowserTool",
          signature: "BrowserLaunchConfig(...) / DrissionPageBrowserTool(...)",
          summary: "浏览器启动配置与工具对象。",
          returns: "objects",
          example: "browser_tool = DrissionPageBrowserTool()"
        }
      ]
    },
    {
      id: "vision",
      title: "tools.vision",
      summary: "AirCV / OpenCV 算法适配与实验层。",
      status: "incubating",
      tags: ["视觉算法", "OpenCV", "AirCV"],
      notes: [
        "当前业务主入口已经更多沉淀到 tools.image。",
        "这里更适合作为算法试验和兼容层。"
      ],
      apis: [
        {
          name: "AirCVMatcher / OpenCVMatcher",
          signature: "AirCVMatcher(...) / OpenCVMatcher(...)",
          summary: "算法适配对象。",
          returns: "Matcher objects",
          example: "matcher = AirCVMatcher()"
        }
      ]
    },
    {
      id: "workflow",
      title: "tools.workflow",
      summary: "流程描述、DSL 适配与 YAML 编排预留层。",
      status: "reserved",
      tags: ["流程", "DSL", "YAML"],
      notes: [
        "当前仍是预留目录。",
        "建议后续承接 YAML 流程定义、可视化流程配置与转换。"
      ],
      apis: [
        {
          name: "planned capability",
          signature: "YAML flow parser / Step DSL adapter / visual flow bridge",
          summary: "后续建议能力，不是当前已落地 API。",
          returns: "N/A",
          example: "Reserved for future workflow tooling."
        }
      ]
    }
  ],
  app: [
    {
      id: "overview",
      title: "app 开发总览",
      summary: "app 层只放业务流程和业务脚本，不放底层通用工具实现。",
      status: "stable",
      tags: ["业务层", "流程", "脚本"],
      notes: [
        "app/flows 负责组装流程和状态机。",
        "app/scripts 负责复用型业务动作块。",
        "app/steps 目前还是兼容层，建议逐步迁移到 scripts + flows。"
      ],
      sections: [
        { title: "推荐职责拆分", body: ["flows: 组织步骤顺序、失败跳转、重试次数、初始化和清理。", "scripts: 一个步骤里真正执行的业务逻辑。", "steps: 当前历史兼容目录，新代码建议少用。"] },
        { title: "推荐开发顺序", body: ["先在 tools 层验证识别和动作能力。", "再在 scripts 中实现可复用业务脚本。", "最后在 flows 中把脚本编排成完整流程。"] }
      ],
      examples: [{ name: "最小业务结构", code: "app/\n  flows/\n    login_flow.py\n  scripts/\n    login_script.py\n  steps/\n    legacy_steps.py" }]
    },
    {
      id: "main_flow",
      title: "app.main_flow 入口",
      summary: "业务入口脚本，负责初始化 TaskManager、Flow 对象并执行主流程。",
      status: "stable",
      tags: ["入口", "TaskManager", "FlowContext"],
      notes: ["入口脚本应尽量薄，只做启动与结束。", "不要把识别、动作、断言逻辑写到 main_flow.py。"],
      sections: [
        { title: "职责", body: ["设置项目根目录和 import 路径。", "初始化 logging。", "创建 TaskManager。", "构建 flow 并运行。", "根据结果决定进程退出码。"] },
        { title: "当前代码结构", body: ["TaskManager 由 PROJECT_ROOT 初始化。", "flow = build_example_flow(PROJECT_ROOT, thread_registry=task_manager.registry)。", "run_main_flow 中执行 flow.run(FlowContext())。"] }
      ],
      examples: [{ name: "入口核心模式", code: "task_manager = TaskManager(PROJECT_ROOT)\nflow = build_example_flow(PROJECT_ROOT, thread_registry=task_manager.registry)\nresult = flow.run(FlowContext())" }]
    },
    {
      id: "flows",
      title: "app.flows 开发文档",
      summary: "flows 层负责把业务脚本编排成可重试、可跳转、可回收的状态机流程。",
      status: "stable",
      tags: ["FlowBuilder", "状态机", "重试", "跳转"],
      notes: ["flows 是业务级编排层，不做底层工具实现。", "每个 step 应该尽量调用 scripts，而不是内联大量逻辑。"],
      sections: [
        { title: "example_flow 的模式", body: ["先准备 signal 和 registry。", "定义 _init_runtime 与 _dispose_runtime。", "使用 FlowBuilder 链式追加 step。", "给每个 step 指定 on_fail、max_attempts、retry_delay。"] },
        { title: "推荐实践", body: ["一个 flow 专注一个业务目标，例如登录、进入页面、执行任务。", "step 名称用业务语义，不要用 step1/step2。", "失败跳转只表达业务恢复逻辑，不混入工具细节。"] }
      ],
      examples: [{ name: "FlowBuilder 用法", code: "return (\n    FlowBuilder('automation_script')\n    .signal(flow_signal)\n    .init(_init_runtime)\n    .dispose(_dispose_runtime)\n    .step('bootstrap', initialize_script, on_fail=FLOW_JUMP_STOP, max_attempts=1, kind='script')\n    .step('prepare', prepare_script, on_fail='bootstrap', max_attempts=2, retry_delay=1.0, kind='script')\n    .build()\n)" }]
    },
    {
      id: "scripts",
      title: "app.scripts 开发文档",
      summary: "scripts 层是可复用的业务动作块，输入是 FlowContext，输出是 StepResult。",
      status: "stable",
      tags: ["FlowContext", "StepResult", "复用脚本"],
      notes: ["scripts 是真正写业务动作的地方。", "每个函数最好只完成一个明确业务意图。"],
      sections: [
        { title: "example_script 的模式", body: ["initialize_script 负责上下文初值。", "prepare_script 负责进入执行前准备。", "execute_script 负责主要业务执行。", "finalize_script 负责收尾。"] },
        { title: "推荐实践", body: ["优先调用 tools.action / tools.matcher / tools.assertion / tools.waiter。", "StepResult.reason 写清楚当前业务结果。", "重要中间结果放进 ctx.shared，供后续 step 复用。"] }
      ],
      examples: [{ name: "脚本函数模板", code: "def execute_script(ctx: FlowContext) -> StepResult:\n    execution_count = int(ctx.shared.get('execution_count', 0)) + 1\n    return StepResult(success=True, reason='script executed', data={'execution_count': execution_count})" }]
    },
    {
      id: "steps",
      title: "app.steps 兼容层文档",
      summary: "steps 目录目前仍可使用，但建议新业务优先写到 scripts 和 flows。",
      status: "legacy",
      tags: ["兼容层", "历史步骤"],
      notes: ["当前 example_steps 的函数风格与 scripts 十分类似。", "长期建议减少 steps 层，避免职责重复。"],
      sections: [
        { title: "当前定位", body: ["承接旧式步骤函数。", "供历史代码平滑迁移。"] },
        { title: "迁移建议", body: ["将共用逻辑移到 app/scripts。", "将步骤顺序与跳转逻辑移到 app/flows。", "最终让 steps 只保留兼容入口或彻底清理。"] }
      ],
      examples: [{ name: "legacy step 模式", code: "def execute(ctx: FlowContext) -> StepResult:\n    execution_count = int(ctx.shared.get('execution_count', 0)) + 1\n    return StepResult(success=True, reason='script executed', data={'execution_count': execution_count})" }]
    },
    {
      id: "development",
      title: "业务流程开发指南",
      summary: "从工具能力到业务流程的推荐开发闭环。",
      status: "stable",
      tags: ["开发流程", "最佳实践", "闭环"],
      notes: ["先验证工具，再沉淀脚本，最后编排流程。", "每个业务步骤都应包含识别、动作、等待、断言、留证。"],
      sections: [
        { title: "推荐闭环", body: ["1. 用 tools.matcher 找目标。", "2. 用 tools.action 执行动作。", "3. 用 tools.waiter 等待状态变化。", "4. 用 tools.assertion 验证结果。", "5. 用 tools.evidence 留证。"] },
        { title: "推荐脚本模板", body: ["一个 script 函数只描述一个业务目的。", "异常时写清楚 reason，不要只返回 failed。", "对于可恢复失败，交给 flow 的 on_fail 和 retry 处理。"] }
      ],
      examples: [{ name: "业务脚本模板", code: "def click_end_game(ctx: FlowContext) -> StepResult:\n    match = MatcherTool().find_by_text(hwnd=ctx.shared['hwnd'], target_text='结束游戏')\n    if not match.success:\n        return StepResult(success=False, reason='未找到结束游戏按钮')\n    action = ActionTool().click_at(*match.screen_center, hwnd=ctx.shared['hwnd'])\n    if not action.success:\n        return StepResult(success=False, reason=action.reason or '点击失败')\n    waited = WaiterTool().wait_text_exists(hwnd=ctx.shared['hwnd'], target_text='确认退出', timeout_s=3.0)\n    return StepResult(success=waited.success, reason='结束游戏点击完成' if waited.success else waited.reason)" }]
    }
  ]
};
