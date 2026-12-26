# One task with Codex CLI or Claude Code

[English home](../../README.md) · [中文首页](../../README.zh-CN.md) · [Script](review_cli.py) · [Offline tests](../../spec/test_client.py)

**For your usual editor or AI chat**, open PatchRetake, choose **Save this version**, work as usual and then choose **Trust and review this change**. The page works with local edits from any source. This option starts no AI client.

**The optional script starts a client.** It can send content to a provider, spend credits, execute tools and modify files under your current client policy. Use a trusted, disposable project with a separate test environment. Keep private data, credentials and production access out of the project. Inspect the client, its configuration, project instructions, tools and account first. Do not run this experiment on unknown code.

## Run one command from the unpacked PatchRetake folder

The script requires an interactive terminal, an already configured client on PATH, a test directory and a new report path outside both folders. Use the real paths of a disposable project and a new report. Choose just one client. Examples use the standard-library unittest runner.

```sh
python3 -I -B examples/integrations/review_cli.py codex /work/shop --out /work/review-1
```

```sh
python3 -I -B examples/integrations/review_cli.py claude /work/shop --out /work/review-2
```

- [Codex exec](https://developers.openai.com/codex/noninteractive/) defaults to read-only. Use an already trusted repository and check the effective permissions first. The script adds no write permission or Git trust exception.
- [Claude Code print mode](https://code.claude.com/docs/en/headless) uses the client's permissions. A task that needs live approval can stop without edits. Use the one-folder page for interactive work.
- Optional flags include `--runner pytest`, `--python /work/test-env/bin/python`, `--tests tests`, `--match test_checkout.py`, `--require-import checkout`, `--probe /work/expectations.json` and `--lang zh`. Check `--help` without starting a client.

1. Enter a one-line task. Check the executable, project and report paths. Type the displayed **START** phrase to save a local snapshot and start one client process. Press Enter instead to cancel. The process receives the task on standard input. No shell command is built from the text. Client output is hidden. The client can keep its own history.
2. A nonzero exit or no eligible change stops the review. A successful exit with changes shows the changed file count and up to 20 paths. Inspect the actual edits separately, including any untracked files. Wait for background work to finish. The script cannot identify authors or detect every background job.
3. Type the new **REVIEW** phrase only if you trust the code and environment. An empty or incorrect response cancels testing. A fresh change while you decide blocks the review. This confirmation controls PatchRetake tests only. It cannot undo earlier actions by the client.
4. Open `report.html`. Code 0 means the selected checks support the fix, 1 flags a problem, and 2 means incomplete evidence, cancellation or an input error. A report may be absent. The starting copy expires after 30 minutes. No automatic rollback, commit, hook, retry or repeated client call is included. Ctrl+C can leave partial edits. Check the working folder before a new attempt.

### What we tested

We ran the installed Codex CLI and Claude Code binaries on macOS arm64 in disposable profiles. A local server returned fixed replies and a test harness applied known file edits while each process was running. The original and updated Python tests ran for real after scripted approval. No hosted model, live model-generated edit, permanent hook, IDE extension or automatic client notification was tested. Real accounts, costs, tool permissions and model behavior depend on the client.

## 中文说明

日常使用建议直接在页面点 **记住当前版本**，照常使用你自己的编辑器或 AI，待修改完成后点 **信任并验收这次修改**。这条路不启动 AI，适合需要随时确认的任务。

上面的两个命令是可选实验。只选一个，替换示例路径并加上 `--lang zh`。指定的临时项目和新报告目录都要放在 PatchRetake 文件夹外。项目应带测试，客户端应当已经安装且配置完毕。Codex 脚本模式默认只读，Claude Code 可能拒绝需要临时批准的修改。脚本不会替你扩大权限。**真实客户端有可能上传内容、使用额度、执行命令和改文件。** 只在不含真实凭据、客户资料和生产权限的隔离项目上尝试。

1. 输入一行任务，检查显示的路径，照屏幕提示输入本次 START 确认词。回车留空就取消。起点保存后启动一次客户端，任务经标准输入传入。脚本不显示客户端输出。客户端有自己的历史和权限设置。
2. 客户端退出后，若有变动，脚本显示文件数和最多 20 个路径。请自行查看实际改动，等后台任务结束。确认信任两个版本和测试环境，才输入新的 REVIEW 确认词。这里的确认只控制 PatchRetake 的测试，客户端之前执行的操作不会撤销。
3. 复测会执行项目代码。未改文件、拒绝、超时、检查时出现新改动或客户端异常退出时，不给通过结论。起点最长有效 30 分钟。中断后请检查残留文件。脚本只包住一次命令行任务，无法识别谁改了文件。

本地验收用了两个真实客户端的独立临时配置。服务的回复、文件改动和确认输入都是预设的，Python 测试实际执行。未验证在线模型自行修复、自动监听或编辑器插件。

## Offline event exercise · 离线事件练习

```sh
python3 -I -B examples/integrations/turn_preview.py event-examples
```

[turn_preview.py](turn_preview.py) creates a temporary fictional store and simulates event pairing, cancellation, duplicate messages and approval. Use a new destination. Only the test executions are real. Never register the exercise as a client hook.

这条练习命令不需要 AI 账号。它模拟开始、结束、重复和取消通知，最终实际运行包邮测试。指定一个没有用过的输出目录。请勿把练习脚本装进客户端。
