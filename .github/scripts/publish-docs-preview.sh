#!/usr/bin/env bash
# Only the base repository is checked out. The Pages branch is read and updated as Git trees.
set -euo pipefail
action=${1:-publish}
[[ "$PR" =~ ^[1-9][0-9]*$ && ( "$action" == publish || "$action" == remove ) ]]
git_dir=$(mktemp -d "$RUNNER_TEMP/preview-git.XXXXXXXX")
git init --quiet --bare "$git_dir"
export GIT_DIR="$git_dir"
git remote add origin "git@github.com:$PREVIEW_REPOSITORY.git"

if [[ "$action" == publish ]]; then
  [[ "$HEAD_SHA" =~ ^[a-f0-9]{40}$ ]]
  export GIT_WORK_TREE="$RUNNER_TEMP/preview"
  cd "$GIT_WORK_TREE"
  test -s dev/index.html
  test -s dev/exercises/index.html
  [[ "$(cat dev/commit.txt)" == "$HEAD_SHA" ]]
  revision="$HEAD_SHA $BUILD_ID $BUILD_ATTEMPT"
  printf '%s\n' "$revision" > dev/preview-build.txt
  git add --force --all .
  site_tree=$(git write-tree)
fi

# Each update replaces or removes one subtree. Retry if another PR changed the branch.
for attempt in 1 2 3 4 5; do
  git fetch --quiet --depth=1 --filter=blob:none origin refs/heads/docs-previews
  current=$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR" \
    --jq 'if .merged then "merged" elif .state == "open" then .head.sha else "closed" end')
  if [[ "$current" == merged ]]; then
    # A queued publish can run after the PR merges.
    action=remove
    message="Retire preview for merged $GITHUB_REPOSITORY#$PR"
  elif [[ "$action" == publish && "$current" == "$HEAD_SHA" ]]; then
    message="Preview $GITHUB_REPOSITORY#$PR at $HEAD_SHA"
  else
    exit 0
  fi
  parent=$(git rev-parse FETCH_HEAD)
  # Reuse unchanged entries by object ID without downloading their contents.
  tree=$({
    git ls-tree "$parent" | awk -F '\t' -v folder="pr-$PR" '$2 != folder'
    if [[ "$action" == publish ]]; then
      printf '040000 tree %s\tpr-%s\n' "$site_tree" "$PR"
    fi
  } | git mktree --missing)
  if [[ "$tree" == "$(git rev-parse "$parent^{tree}")" ]]; then break; fi
  commit=$(git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
    commit-tree "$tree" -p "$parent" -m "$message")
  if git push origin "$commit:refs/heads/docs-previews"; then break; fi
  [[ "$attempt" != 5 ]] || exit 1
  sleep "$attempt"
done
[[ "$action" == publish ]] || exit 0

# Allow time for both the Pages build and its deployment. Require this run's
# marker before advertising the URL.
url="https://${PREVIEW_REPOSITORY%/*}.github.io/${PREVIEW_REPOSITORY#*/}/pr-$PR/dev/"
deadline=$((SECONDS + 15 * 60))
for ((attempt=1; SECONDS < deadline; attempt++)); do
  if [[ "$(curl -fsSL --max-time 8 "${url}preview-build.txt?run=$BUILD_ID-$BUILD_ATTEMPT-$attempt")" == "$revision" ]]; then
    exit 0
  fi
  sleep 8
done
echo "Timed out waiting for GitHub Pages to serve the new preview." >&2
exit 1
