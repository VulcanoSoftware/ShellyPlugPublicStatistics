#!/usr/bin/env bash
# Usage: publish.sh [FOLDER SOURCE]
# Replaces FOLDER on the gh-pages branch with SOURCE, and removes previews of closed pull requests.
# The branch always has one commit, so previews do not make the repository grow.
set -euo pipefail
folder=${1:-} source=${2:+$(realpath "$2")}
remote=${PAGES_REMOTE:-"https://x-access-token:${GH_TOKEN:-}@github.com/${GH_REPO:-}.git"}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

git init --quiet "$work/pages"
cd "$work/pages"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git remote add origin "$remote"

for attempt in 1 2 3 4 5 6; do
  # Start from what is live now; another pull request may have been published meanwhile.
  old=$(git ls-remote origin refs/heads/gh-pages | cut -f1)
  git checkout --quiet --orphan "new-$attempt"
  git rm -rq --ignore-unmatch . 2> /dev/null || true
  if [ -n "$old" ]; then
    git fetch --quiet --depth 1 origin gh-pages
    git checkout --quiet FETCH_HEAD -- .
  fi
  open=$(gh api --paginate "repos/$GH_REPO/pulls?state=open&per_page=100" --jq '.[].number')
  for preview in pr-preview/pr-*; do
    grep -qx "${preview##*-}" <<< "$open" || rm -rf "$preview"
  done
  if [ -n "$folder" ]; then
    if [ "$folder" = . ]; then
      find . -mindepth 1 -maxdepth 1 ! -name .git ! -name pr-preview -exec rm -rf {} +
    else
      rm -rf "./$folder"
    fi
    find "$source" -type l -delete
    mkdir -p "$folder"
    cp -R "$source/." "$folder/"
  fi
  touch .nojekyll
  git add --all --force
  if [ -n "$old" ] && [ "$(git write-tree)" = "$(git rev-parse 'FETCH_HEAD^{tree}')" ]; then
    echo "Nothing changed"
    exit 0
  fi
  git commit --quiet --message "Publish the website"
  if git push --quiet --force-with-lease="refs/heads/gh-pages:$old" origin HEAD:refs/heads/gh-pages; then
    exit 0
  fi
  sleep $((attempt * 3))
done
echo "Could not publish; another run kept changing gh-pages" >&2
exit 1
