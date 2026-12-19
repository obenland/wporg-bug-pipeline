#!/bin/bash
# Fetch closed issues and all issue comments per repo into JSON files.
for r in wordpress.org wporg-mu-plugins wporg-main-2022 wporg-developer wporg-theme-directory wporg-parent-2021 pattern-directory wporg-two-factor five-for-the-future wordcamp.org wporg-news-2021 wporg-photo-directory wporg-contributor-dashboard wporg-code-analysis wporg-developer-blog wporg-contributor-orientation wporg-gp-engagement wporg-showcase-2022 wporg-repo-tools; do
  [ -s "$r.issues.json" ] || gh api --paginate "repos/WordPress/$r/issues?state=closed&per_page=100" --jq '.[] | select(.pull_request|not) | {number,title,body,labels:[.labels[].name],user:.user.login,created_at,closed_at,state_reason,html_url}' > "$r.issues.json"
  [ -s "$r.comments.json" ] || gh api --paginate "repos/WordPress/$r/issues/comments?per_page=100" --jq '.[] | {issue:(.issue_url|split("/")|last|tonumber),user:.user.login,created_at,body,author_association}' > "$r.comments.json"
  echo "$r $(wc -l < $r.issues.json) issues $(wc -l < $r.comments.json) comments"
done
