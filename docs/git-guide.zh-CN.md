# Stardew Anima 的 Git 操作手册

这份手册使用 Windows PowerShell。项目的 GitHub 仓库是 [mingkeeper/stardew-anima](https://github.com/mingkeeper/stardew-anima)。下文用 `origin` 表示这个远端，`main` 是集成分支，每项开发工作在自己的任务分支上完成。

## 进入正确的目录

在这台电脑上，打开工作区里的 `stardew-anima-dev`。同级的 `stardew-anima-main` 是保留的源码副本。今后换电脑时，从计划存放项目的父目录克隆一次。

```powershell
git clone https://github.com/mingkeeper/stardew-anima.git stardew-anima-dev
cd stardew-anima-dev
```

已有克隆时，直接在开发目录执行下面三条。第一条确认项目根目录，第二条显示推送目标，第三条显示当前分支和待处理的文件。

```powershell
git rev-parse --show-toplevel
git remote get-url --push origin
git status --short --branch
```

### 首次配置署名和登录

提交署名保存在 Git 历史里。先用 `git config --get user.name` 和 `git config --get user.email` 查看当前值。需要配置时，把下面引号里的文字换成自己的信息。`--local` 使设置只对当前仓库生效。希望隐藏个人邮箱时，可以在 GitHub 的 **Settings → Emails** 复制自己的 `noreply` 地址。[GitHub 提交邮箱说明](https://docs.github.com/zh/account-and-profile/how-tos/email-preferences/setting-your-commit-email-address)

```powershell
git config --local user.name "你的提交显示名"
git config --local user.email "你的 GitHub 提交邮箱"
```

推送需要有写权限的 GitHub 账号。Git for Windows 配有 Git Credential Manager 时，运行下面的命令，在 GitHub 网页完成授权。之后可用 `git credential-manager github list` 查看已登录账号。[GitHub 的 Windows 认证说明](https://docs.github.com/zh/get-started/git-basics/caching-your-github-credentials-in-git)

```powershell
git credential-manager github login --browser
```

## 开始或继续一项工作

先运行 `git branch -vv`。星号标出当前分支，方括号显示它跟踪的远端分支。接续已有任务时，切换到它的分支。切换前用 `git status` 确认已经妥善保存当前改动。

新任务从最新的远端基线创建分支。下例中的 `docs/update-git-guide` 是示例名称，使用时按任务替换。

```powershell
git fetch origin
git switch --no-track -c docs/update-git-guide origin/main
```

`fetch` 更新本地记录的远端分支位置，工作区文件保持原样。`--no-track` 让任务分支首次推送时再建立与远端同名分支的跟踪关系。

## 把选定的文件提交到本地

以修改本手册为例，先查看改动，再按路径暂存。短状态中 `??` 表示新文件，左列标记暂存区的变化，右列标记工作区的变化。`git diff` 显示已跟踪文件中尚未暂存的改动，新文件在 `git add` 后可以完整审阅。

```powershell
git status --short
git diff
git add -- docs/git-guide.zh-CN.md
git diff --cached
git diff --cached --check
```

确认暂存区只包含本次要交付的内容。同一文件混有不同任务时，用 `git add -p -- 文件路径` 挑选改动块。暂存错了本手册，可以用 `git restore --staged -- docs/git-guide.zh-CN.md` 撤销暂存，编辑内容仍在工作区。[git restore 用法](https://git-scm.com/docs/git-restore)

文档改动核对链接和命令。涉及 Python 行为时，在仓库根目录运行 `uv run --locked --extra dev python -m pytest`。检查通过后再提交，一次提交说明一件事。

```powershell
git commit -m "docs: 更新 Git 操作手册"
git show --stat --oneline HEAD
git status --short --branch
```

`git commit` 把暂存的版本记录在本机。暂存后又编辑过同一文件时，根据 `git diff` 确认是否要重新暂存。

## 推送到 GitHub 并验证

先运行 `git branch --show-current`，确认输出是预期的任务分支。首次推送按下面的顺序执行。第一条预演本次推送，第二条实际上传并设置跟踪关系。以后在该分支继续提交时，直接运行 `git push`。[git push 用法](https://git-scm.com/docs/git-push)

```powershell
git push --dry-run origin HEAD
git push -u origin HEAD
```

用远端分支的提交号确认上传结果。这两条查询输出的完整提交号应相同，远端查询的第二列应为 `refs/heads/当前分支名`。

```powershell
$branch = git branch --show-current
git rev-parse HEAD
git ls-remote --exit-code origin "refs/heads/$branch"
```

任务需要合入 `main` 时，在 GitHub 创建 Pull Request，选择 `mingkeeper/stardew-anima` 的 `main` 为 **base**，本次任务分支为 **compare**。写明改动用途和已运行的检查。PR 合并后，在干净的工作区执行 `git switch main`，再执行 `git pull --ff-only` 更新本地基线。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| 提示 `not a git repository` | 回到 `stardew-anima-dev`，用 `git rev-parse --show-toplevel` 核对目录。 |
| 提交提示 `nothing to commit`，GitHub 上还看不到改动 | 用 `git status --short --branch` 和 `git log -1 --oneline` 区分尚未暂存、已经本地提交或位于其他分支，再与远端同名分支的提交号比对。 |
| 推送提示 `non-fast-forward` | 先 `git fetch origin`。设置 `$branch = git branch --show-current`，用 `git log --oneline --left-right "HEAD...origin/$branch"` 查看双方新增提交。当工作区干净时，用 `git merge "origin/$branch"` 合入同一任务分支的远端改动，复核后正常推送。 |
| 合并出现冲突 | 运行 `git status` 找出冲突文件，逐处核对双方内容，编辑后按路径 `git add`，再执行 `git merge --continue` 并重跑受影响的测试。如果合并开始前工作区干净，决定取消本次合并时可用 `git merge --abort`。 |
| GitHub 拒绝写入或返回 403 | 用 `git remote get-url --push origin` 核对仓库，用 `git credential-manager github list` 核对账号。确认该账号拥有写权限，并查看 GitHub 返回的分支保护或仓库规则提示。 |
| 连接 `github.com:443` 超时 | 用 `git ls-remote --exit-code origin refs/heads/main` 单独测试读取。如果浏览器依赖 Windows 的代理，核对 Git 使用的代理地址和端口。当前机器的代理设置记录在本仓库的本地配置里。 |
| 已推送的普通提交需要撤回 | 用 `git log --oneline` 找到目标提交，在任务分支执行 `git revert 提交号` 生成回退提交，验证后推送。已经合入 `main` 的 PR 可以从 GitHub 发起回退 PR。 |
