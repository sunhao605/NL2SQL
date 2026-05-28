#!/usr/bin/env bash
# 将本项目发布到 GitHub 仓库 NL2SQL（需已安装并完成 gh 登录）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

REPO_NAME="${1:-NL2SQL}"
GITHUB_USER="${GITHUB_USER:-sunhao605}"

# 优先使用 PATH 中的 gh，否则用本机常见路径
if command -v gh >/dev/null 2>&1; then
  GH=gh
elif [ -x "/tmp/gh-install/gh_2.93.0_macOS_arm64/bin/gh" ]; then
  GH="/tmp/gh-install/gh_2.93.0_macOS_arm64/bin/gh"
else
  echo "未找到 gh，请先安装: https://cli.github.com/"
  echo "  brew install gh   # 或从官网下载"
  exit 1
fi

if ! "$GH" auth status >/dev/null 2>&1; then
  echo "请先登录 GitHub："
  echo "  $GH auth login"
  exit 1
fi

GIT=/usr/bin/git
if ! command -v "$GIT" >/dev/null 2>&1; then
  GIT=git
fi

if ! "$GIT" rev-parse --git-dir >/dev/null 2>&1; then
  echo "当前目录不是 git 仓库"
  exit 1
fi

REMOTE="git@github.com:${GITHUB_USER}/${REPO_NAME}.git"

if "$GH" repo view "${GITHUB_USER}/${REPO_NAME}" >/dev/null 2>&1; then
  echo "仓库已存在: https://github.com/${GITHUB_USER}/${REPO_NAME}"
else
  echo "创建仓库 ${REPO_NAME} …"
  "$GH" repo create "$REPO_NAME" \
    --public \
    --description "智能问数平台 - NL2SQL 自然语言查数 + 可视化" \
    --confirm
fi

if "$GIT" remote get-url origin >/dev/null 2>&1; then
  "$GIT" remote set-url origin "$REMOTE"
else
  "$GIT" remote add origin "$REMOTE"
fi

"$GIT" branch -M main 2>/dev/null || true
"$GIT" push -u origin main

echo ""
echo "完成: https://github.com/${GITHUB_USER}/${REPO_NAME}"
