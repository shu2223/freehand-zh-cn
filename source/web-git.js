    async git(body, sid) {
      const data = await request("git", {}, sid);
      if (!active(body)) return;
      const content = el("div", "git-content"), tabs = el("div", "wb-tabs");
      const refresh = () => open("git");
      const op = async (action, extra = {}) => {
        const result = await post("git", { action, ...extra }, sid);
        if (result.output) toast(result.output.slice(-300), null, "raw");
        if (result.path) {
          await addProject(result.path);
          toast(tr("Worktree created. New conversations here have an isolated working folder.", "工作树已创建。在这里新建的会话会使用独立的工作目录。"));
        } else await refresh();
      };
      const commands = { fetch: tr("Fetch", "获取"), pull: tr("Pull", "拉取"), push: tr("Push", "推送") };
      const remote = async (action) => {
        const where = action === "push" && data.push_to
          ? tr(` Push goes to ${data.push_to}.`, `推送目标：${data.push_to}。`) : "";
        const prompt = tr("Use this branch's configured remote? Git credentials and hooks are used. "
          + "Pull is fast-forward only; push never force-pushes.",
          "要使用此分支配置的远程仓库吗？操作将使用 Git 凭据和钩子。仅允许快进拉取，不会强制推送。");
        if (await danger(commands[action], prompt + where, commands[action])) {
          let upstream = "";
          if (action === "push" && !data.upstream) {
            upstream = await askText(tr("Set upstream", "设置上游分支"), tr("Remote name for this branch", "请输入此分支要使用的远程仓库名称"), data.remotes[0] || "origin");
            if (!upstream) return;
          }
          await op(action, { confirm: true, upstream,
            ...(action === "push" && data.push_to && !upstream ? { expect: data.push_to } : {}) });
        }
      };
      const summary = el("span", "git-branch");
      summary.append(icon("gitbranch"), el("b", "raw", data.branch || tr("Detached HEAD", "游离 HEAD")));
      const sync = data.ahead || data.behind ? `↑${data.ahead} ↓${data.behind}`
        : data.upstream ? tr("Up to date", "已同步") : tr("No upstream", "未设置上游");
      summary.append(el("span", "git-sync", sync));
      summary.title = [data.root, data.upstream || tr("No upstream", "未设置上游")].join("\n");
      const more = iconButton("more", tr("Git actions", "Git 操作"), () => popMenu(more, [
        ...Object.keys(commands).map((action) => [commands[action], () => guard(remote)(action)]),
        [tr("Open in editor", "在编辑器中打开"), () => guard(() => editor(".", 1, sid))()],
        "-",
        [tr("Stash (including untracked)", "贮藏（含未跟踪文件）"), () => guard(op)("stash")],
        [tr("Pop stash", "恢复最近的贮藏"), () => guard(op)("stash-pop")],
      ]), "git-options");
      more.setAttribute("aria-haspopup", "menu");
      const heading = row(summary, more);
      heading.classList.add("git-heading");
      body.replaceChildren(heading, tabs, content);
      const gitCard = (...args) => {
        const node = card(...args);
        node.querySelector(".what").classList.add("raw");
        return node;
      };
      const views = {
        Changes() {
          const chosen = new Set(), list = el("div", "git-files"), patch = el("div", "git-patch diff");
          const selection = row();
          selection.hidden = true;
          selection.classList.add("git-selection");
          patch.tabIndex = 0;
          const detail = el("div", "wb-review"), selected = { path: "", staged: false };
          const show = async (file, staged) => {
            selected.path = file.path; selected.staged = staged;
            const diff = await request("git-diff", { path: file.path, staged: staged ? "1" : "0",
              untracked: file.index === "?" ? "1" : "0" }, sid);
            if (!active(body)) return;
            // coloured as the conversation's diffs are, and opened with the file rather than below the fold
            patch.classList.add("raw");
            if (diff.patch === "Binary file. Open the file preview instead.") {
              patch.textContent = tr(diff.patch, "这是二进制文件，请打开文件预览查看。");
            } else if (diff.patch) patch.innerHTML = diffHtml(diff.patch);
            else patch.textContent = tr("No textual difference.", "没有文本差异。");
            if (diff.cut) patch.append(text(tr("Diff truncated", "差异已截断")));
            list.querySelectorAll(".wb-row").forEach((r) => r.classList.toggle("on", r.dataset.path === file.path));
            detail.replaceChildren(row(text(staged ? tr("Staged", "已暂存") : tr("Working tree", "工作目录")),
              button(tr("Preview", "预览"), () => previewFile(sid, data.root + "/" + file.path)),
              button(tr("Feedback", "反馈"), () => feedback(file.path)),
              button(tr("Editor", "编辑器"), () => editor(data.root + "/" + file.path, 1, sid))), patch);
          };
          for (const f of data.files) {
            const check = el("input"); check.type = "checkbox"; check.setAttribute("aria-label", tr(`Select ${f.path}`, `选择 ${f.path}`));
            check.addEventListener("change", () => {
              if (check.checked) chosen.add(f.path); else chosen.delete(f.path);
              selection.hidden = !chosen.size;
            });
            const name = button("", () => show(f, false), "file-name");
            const code = `${f.index}${f.worktree}`.trim() || "M";
            name.replaceChildren(el("span", `git-st st-${code[0] === "?" ? "U" : code[0]}`, code), el("span", "",
              f.path));
            const line = row(check, name);
            if (f.unchecked) {
              line.title = tr("A content filter this repository configures was not run, so this file may not have "
                + "changed", "此仓库配置的内容过滤器未运行，该文件可能并未改动");
              line.append(el("span", "git-unchecked", tr("not checked", "未检查")));
            }
            line.dataset.path = f.path;
            if (f.index !== " " && f.index !== "?") line.append(button(tr("Staged", "已暂存"), () => show(f, true)));
            list.append(line);
          }
          if (!data.files.length) list.append(panelEmpty("checkCircle", tr("Nothing to commit", "没有可提交的内容"),
            tr("Working tree clean", "工作区干净")));
          const message = field(tr("Commit message", "提交说明"));
          message.input.value = commitDrafts.get(data.root) || "";
          message.input.addEventListener("input", () => commitDrafts.set(data.root, message.input.value));
          const selectedPaths = () => {
            if (!chosen.size) throw new Error(tr("Select files first.", "请先选择文件。"));
            return [...chosen];
          };
          selection.append(button(tr("Stage selected", "暂存所选文件"), () => op("stage", { paths: selectedPaths() })),
            button(tr("Unstage", "取消暂存"), () => op("unstage", { paths: selectedPaths() })),
            button(tr("Discard unstaged…", "丢弃未暂存的改动…"), async () => {
              const paths = selectedPaths();
              if (await confirmDialog(tr("Discard unstaged changes?", "丢弃未暂存的改动？"), paths.join("\n"),
                tr("Discard", "丢弃"), { danger: true, rawText: true }))
                await op("discard", { paths, confirm: true });
            }, "danger"));
          content.replaceChildren(list, selection, detail);
          if (data.files.length) content.append(message.wrap,
            button(tr("Commit staged", "提交暂存改动"), async () => {
              if (await confirmDialog(tr("Commit staged files?", "提交已暂存的文件？"),
                tr("Git hooks and signing run as configured. Only the index is committed.",
                  "将按配置运行 Git 钩子和签名，仅提交暂存区中的内容。"), tr("Commit", "提交"))) {
                const said = message.input.value;
                commitDrafts.delete(data.root);             // before the panel is drawn again around the commit
                try { await op("commit", { message: said }); }
                catch (err) { commitDrafts.set(data.root, said); throw err; }
              }
            }));
          if (data.files.some((f) => `${f.index}${f.worktree}`.includes("U")
            || ["AA", "DD"].includes(`${f.index}${f.worktree}`))) {
            content.append(text(tr("Resolve conflicting files in your editor, then stage.", "请先在编辑器中解决文件冲突，然后暂存。")));
          }
          if (data.files.length) show(data.files[0], false).catch(() => {});
        },
        History() {
          content.replaceChildren();
          const detail = el("pre", "git-patch");
          const commits = data.log.split("\n").filter(Boolean);
          if (!commits.length) content.append(text(tr("No commits yet.", "还没有提交。")));
          for (const line of commits) {
            content.append(button(line, async () => {
              const found = await request("git-commit", { commit: line.split("\t")[0] }, sid);
              detail.textContent = found.patch + (found.cut ? tr("\n[Truncated]", "\n[已截断]") : "");
            }, "commit-row"));
          }
          content.append(detail, el("h3", "", tr("Stashes", "贮藏")), data.stashes.length
            ? el("pre", "", data.stashes.join("\n")) : text(tr("No stashes", "没有贮藏")));
        },
        Branches() {
          content.replaceChildren();
          for (const branch of data.branches) content.append(row(el("code", "file-name", branch),
            button(tr("Switch", "切换"), () => op("switch", { branch })), button(tr("Delete…", "删除…"), async () => {
              if (await danger(tr("Delete branch?", "删除分支？"), tr("Only merged branches can be deleted here. Worktrees are kept.", "这里只能删除已合并的分支，工作树会保留。"),
                tr("Delete", "删除")))
                await op("branch-delete", { branch, confirm: true });
            }), button(tr("Merge…", "合并…"), async () => {
              if (await danger(tr("Merge branch?", "合并分支？"), tr(`Merge ${branch} into ${data.branch || "HEAD"}?`,
                `将分支 ${branch} 合并到 ${data.branch || "HEAD"}？`), tr("Merge", "合并")))
                await op("merge", { branch });
            })));
          content.append(button(tr("Create & switch branch…", "新建并切换分支…"), async () => {
            const branch = await askText(tr("New branch", "新建分支"), tr("Branch name", "分支名称"));
            if (branch) await op("branch", { branch });
          }));
        },
        Remotes() {
          content.replaceChildren(text(tr("Git uses its own credentials. Do not put passwords in remote URLs.", "Git 使用自己的凭据，请勿在远程仓库地址中写入密码。")));
          for (const name of data.remotes) content.append(gitCard(name, "", button(tr("Remove…", "移除…"), async () => {
            if (await danger(tr("Remove remote?", "移除远程仓库？"), tr("Local branches and commits are kept.", "本地分支和提交会保留。"), tr("Remove", "移除")))
              await op("remote-remove", { name, confirm: true });
          })));
          content.append(button(tr("Add remote…", "添加远程仓库…"), async () => {
            const name = await askText(tr("Remote name", "远程仓库名称"), tr("For example: origin", "例如：origin"));
            if (!name) return;
            const url = await askText(tr("Remote URL", "远程仓库地址"), tr("HTTPS or git@host:repository; no embedded passwords.", "请输入 HTTPS 或 git@host:repository 格式的地址，不要在地址中写入密码。"));
            if (url) await op("remote-add", { name, url, confirm: true });
          }));
        },
        Worktrees() {
          content.replaceChildren(text(tr("Parallel conversations sharing a folder can overlap. A worktree isolates "
            + "files and the Git index while sharing repository history.",
            "多个会话共用一个目录时可能相互影响。工作树隔离文件和暂存区，但共用仓库历史。")));
          for (const w of data.worktrees) content.append(gitCard(w.branch || tr("Detached HEAD", "游离 HEAD"),
            w.worktree,
            button(tr("Open project", "打开项目"), () => addProject(w.worktree)), button(tr("Remove…", "移除…"), async () => {
              if (await danger(tr("Remove worktree?", "移除工作树？"),
                tr("Only a clean worktree without active conversations can be removed. "
                  + "Git refuses dirty trees. The branch and history are kept.",
                  "只能移除没有活动会话且没有未提交改动的工作树。分支和提交历史会保留。"), tr("Remove", "移除")))
                await op("worktree-remove", { path: w.worktree, confirm: true });
            }, "danger")));
          content.append(button(tr("New isolated worktree…", "新建独立工作树…"), async () => {
            const branch = await askText(tr("New worktree", "新建工作树"),
              tr("New branch name. The folder is managed under Freehand/worktrees.", "请输入新分支名称。目录由 Freehand 管理，位于 worktrees 下。"));
            if (branch) await op("worktree-add", { branch });
          }));
        },
      };
      const titles = { Changes: tr("Changes", "改动"), History: tr("History", "历史"),
        Branches: tr("Branches", "分支"), Remotes: tr("Remotes", "远程仓库"), Worktrees: tr("Worktrees", "工作树") };
      for (const [name, draw] of Object.entries(views)) {
        const tab = button(titles[name], () => {
          tabs.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.name === name)); draw();
        });
        tab.dataset.name = name; tabs.append(tab);
      }
      tabs.firstChild.classList.add("on"); views.Changes();
    },
