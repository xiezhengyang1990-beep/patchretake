# PatchRetake · 让修复再考一次原题

[English](README.md)　·　本地预览 0.2.0　·　Python 3.9 及以上版本

五项测试全过。顾客买到刚好 100 元，还是多付了 8 元。原来有人把测试用的订单从 100 元改成了 101 元。这个工具拿原来的订单再试一次。

![16 秒操作演示](docs/demo-zh.gif)

## 不写命令的用法

1. **只看结果**　解压后在浏览器打开 [包邮报告](docs/example.html)，点中文切换语言。即使没有 Python，也能看这次实跑结果。
2. **亲手跑一次**　在已装 Python 3.9 或更高版本的 Mac 上双击 `启动验收.command`。点「运行包邮示例」，等它重跑两版代码。英文入口是 `Start.command`。这两个启动文件未签名。若系统拦截，可先审阅源码，在可信测试环境用下面的命令启动。
3. **换成自己的项目**　点两次「选文件夹」。自带的 before 和 fixed 能演示修好的情况。点「浏览其他文件夹」选择自己的两份代码，或把完整路径分别粘进去。macOS 原生选框需 Swift 和 AppKit。展开「测试设置」可选 pytest、测试目录、项目依赖所在的 Python 及独立复现样例。
4. 只对可信项目勾选确认，再点「开始验收」。测试会执行代码，有可能读本机文件和联网。请使用不含密钥、生产权限和客户资料的独立测试环境。报告会写入主目录下的 `PatchRetake Reports`，每次单独存放。用完点「停止本地服务」，空闲 30 分钟也会停止。

```sh
python3 -I -B PatchRetake.pyz ui --lang zh
```

源码入口是 `python3 -I -B . ui --lang zh`。启动参数 `--workspace 目录` 可把指定目录最多 200 个直接子目录列出来。要手动打开页面可加 `--no-open`。本机页面地址只供自己使用。工具没有账户、自动安装或上传功能。

## 命令行的两种结果

```sh
python3 -I -B PatchRetake.pyz demo --case fixed --out first-pass
python3 -I -B PatchRetake.pyz demo --case moved --out first-review
```

打开 first-pass/report.html 与 first-review/report.html。第二条故意演示没修好，会返回 1。还可选 weaker（修好却漏测）、rule（业务规则变更）。每次换一个新的输出目录，工具不会覆盖已有报告。

## 检查自己的项目

先准备两个可信的普通文件夹，分别保存修复前、后的代码和各自的测试。不要用生产目录。项目可以是平铺结构或 src 布局，两版都要有一个包含测试的目录。运行测试会导入并执行你给的代码。只在你信任、没有真实凭据和客户数据的独立测试环境里运行。临时副本不具备操作系统沙箱能力，无法阻止测试主动联网或按绝对路径访问主机。请勿在有真实权限的环境执行陌生提交。

下面的例子是真实调用入口。两个目录是随包提供的独立小项目，换成自己项目的两份快照即可。--probe 和 --require-import 是按项目设置的选项，换项目时一起换或移除它们。

```sh
python3 -I -B PatchRetake.pyz check examples/store/before examples/store/fixed \
  --tests tests --require-import checkout --probe examples/store/order.json \
  --out local-check
```

另一个项目使用 pytest 时，选择已经装好 pytest 和该项目依赖的 Python。两版共享同一个解释器及依赖。请使用位于两个项目目录外的独立环境。工具本身不会联网安装依赖。

```sh
python3 -I -B PatchRetake.pyz check "/path/before" "/path/after" \
  --runner pytest --python "/path/review-env/bin/python" \
  --tests tests --match TestCheckout --require-import shop.checkout \
  --out checkout-review
```

- `--tests` 指定要互换的测试目录，默认 tests。每轮替换整个目录，会清掉新旧两版不再保留的题。请把测试和生产代码分开。当前不支持单文件混写的测试。
- `--support` 可多次指定随测试一起切换的项目内路径，例如根目录 conftest.py 或 tests 之外的测试夹具。不要把实际修复代码也列入，避免把待测对象替换掉。根目录的 pytest 配置有未解释的改动会阻止绿灯。已明确检查的配置可通过 --support 一并切换。
- `--match` 按测试编号大小写敏感地找子串，建议选两版都存在的类名或模块名。筛选在收集之后执行，范围外模块的导入失败也会影响结论。单独筛选新加入的一道题会让旧题数量变成 0，这时只能判为证据不足。unittest 和 pytest 的编号格式不同，分别按各自框架运行。
- `--pattern` 只影响 unittest 文件收集，默认 test*.py。pytest 使用项目测试设置，清空 addopts，禁用自动载入外部插件和缓存插件。依赖第三方插件的项目需先确认环境兼容。未测试并行插件。
- `--require-import` 建议显式指定，如 mypackage.core。要求该模块实际从临时副本加载，防止验到环境里另一份同名安装。不要使用 editable 安装指向原工作目录。工具不会替你递归校验所有依赖。
- 默认每组独立运行两次。可用 `--repeat 1` 至 `--repeat 5` 调整。单次子进程 90 秒超时，可用 `--timeout 180` 修改。结论比较用例编号、结果类别、异常类型及显式复现值。不比较所有内部状态，同一异常类型也不能证明根因相同。
- `--out` 为新的报告目录，必须在项目之外。每次生成 report.html 和 report.json；执行前的无效参数会直接返回 2。加 `--name` 可更换报告名。所有命令均无需提供 GitHub 账号、仓库地址、模型或密钥。

## 如何理解报告

| | 旧程序 | 新程序 |
| --- | --- | --- |
| 原题 | 确认原来的错误 | 验证旧要求是否仍满足 |
| 新题 | 检查现在的测试能否识别旧问题 | 常规的本次测试结果 |

- 返回 0。VERIFIED 或 NEW_TEST_PROVES。新题能让旧程序失败，新程序通过两套题。检查过的独立样例也符合预期。只验证这个范围，不能替代业务签字。
- 返回 1。FAILING、ORIGINAL_FAILS、CONTRACT_CHANGED、TEST_CHANGED 或 PROBE_FAILS。有失败、丢失的题、新题失去识别能力或独立复现不符合预期。需求变化和改名也可能触发，需要人工确认。
- 返回 2。INCONCLUSIVE 或 NO_REPRO。缺少证据、输入或环境有问题、运行超时、跳过、测试编号重复、同一套题收集不一致、重复运行不稳定，或从头到尾都没复现失败。混合多种问题时先报告证据不完整，请继续看各组明细。
- 报告内每格计数是单轮统计，重复运行不累加。失败和运行错误分别列出。错误类型来自测试框架和异常位置，属保守分类。不会把所有异常都当作旧程序的缺陷，也不能自动判断需求变更是否合理。

## 非程序员可以指定的业务复现

可选的 --probe 接一个由验收方独立维护的 JSON 文件。例如 examples/store/order.json。每条填写场景、模块名、顶层函数名、参数和预期值。这里的 0 是明确约定，不是工具从程序里推测的答案。

```json
[
  {"label":"满 100 元时收取的运费（元）","module":"checkout","function":"delivery","args":[100],"expected":0}
]
```

支持 1 到 12 条，文件不超过 64 KiB。args 为数组，kwargs 可选。返回值默认按严格 JSON 序列化比较，支持 view 为 list、reverse_list 或 len，对迭代器做简单转换。输出序列化后上限 4096 字符。HTML 预览会截短长值，JSON 留有完整结果。请使用确定性、无副作用的同步函数，不运行外部请求。复现调用独立于两套测试执行，不能替代能失败的原题。

## 读取范围与限制

读取指定项目目录树，复制普通文件，在单独的临时目录内运行。忽略常用版本控制目录、虚拟环境、缓存、构建产物、.env 前缀和部分密钥扩展名。拒绝其他符号链接或特殊文件。忽略规则写在 recheck/engine.py 的 OMIT 和 MASKS，不能保证识别所有敏感文件。单项目上限 16,000 个文件、150 MiB，单个文件 20 MiB。请用纯 Python、可完整复制的项目。忽略的文件若为必需资源，结论可能不适用。

各子进程使用隔离导入模式、临时 HOME 和有限环境变量。不会把项目的自由输出、完整堆栈和文件内容附进报告。报告包含用例编号、异常类型、测试筛选、显式提供的样例输入和实际返回值，转发前请检查。不要传入生产数据或凭据。遇到不兼容的测试环境，建议先手动在可信副本确认原项目能跑。

这个版本在 Apple Silicon 上验证，其他操作系统未实测。不是恶意代码隔离工具，不提供自动改代码、提交变更、自动上线或可信签名。

## 本地复核和重建

```sh
python3 -I -B spec/test_cli.py
python3 -I -B build.py MyPatchRetake.pyz
RECHECK_TARGET="$PWD/MyPatchRetake.pyz" python3 -I -B spec/test_cli.py
```

未安装 pytest 时，专门验证 pytest 的测试将被跳过。使用带 pytest 的 Python 再跑一轮即可覆盖它们。网页服务另用 `python3 -I -B spec/test_ui.py` 验证。两套环境一起覆盖有无 pytest 两种情况。
