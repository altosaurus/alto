#!/usr/bin/env bash
# Stage the verified candidate as a draft until GitHub confirms every asset's digest.
set -euo pipefail
export LC_ALL=C
tag=$GITHUB_REF_NAME
if ! gh release view "$tag" --json isDraft >/dev/null 2>&1; then
    gh release create "$tag" --draft --verify-tag --title "Alto ${tag#v}" --notes-file notes.md
fi
draft=$(gh release view "$tag" --json isDraft --jq .isDraft)
uploaded=$(gh release view "$tag" --json assets --jq '.assets[].name')
release_url=$(gh release view "$tag" --json apiUrl --jq .apiUrl)

# The first published Alto release with an exact copy owns that source download.
gh api --paginate 'repos/{owner}/{repo}/releases?per_page=100' |
    jq -s --arg tag "$tag" 'add | map(select(.draft == false and .prerelease == false and .tag_name != $tag))
        | sort_by(.published_at, .id) | [.[].assets[] | select(.state == "uploaded")]' > "$RUNNER_TEMP/prior-assets"

(cd dist && sha256sum *) | sort > "$RUNNER_TEMP/reviewed"
notes="$RUNNER_TEMP/release-notes.md"
cp notes.md "$notes"
printf '\n## Qt source downloads\n\n' >> "$notes"
: > "$RUNNER_TEMP/reused"
if [[ "$draft" != true ]]; then
    body=$(gh release view "$tag" --json body --jq .body)
fi
while read -r digest name; do
    case "$name" in
        qt-everywhere-src-*.tar.xz|pyside-setup-everywhere-src-*.tar.xz)
            url="$GITHUB_SERVER_URL/$GITHUB_REPOSITORY/releases/download/$tag/$name"
            prior=
            # Keep a source already attached to this draft and verify it below.
            if ! grep -Fxq -- "$name" <<< "$uploaded"; then
                prior=$(jq -r --arg name "$name" --arg digest "sha256:$digest" '
                    first(.[] | select(.name == $name and .digest == $digest)
                        | .browser_download_url) // empty' "$RUNNER_TEMP/prior-assets")
            fi
            printf -- '- [%s](%s)\n' "$name" "${prior:-$url}" >> "$notes"
            if [[ -n "$prior" ]]; then
                printf '%s  %s\n' "$digest" "$name" >> "$RUNNER_TEMP/reused"
                if [[ "$draft" != true && "$body" != *"($prior)"* ]]; then
                    echo "Missing release note link for $name: $prior" >&2
                    exit 1
                fi
                continue
            fi
            ;;
    esac
    if [[ "$draft" == true ]] && ! grep -Fxq -- "$name" <<< "$uploaded"; then
        gh release upload "$tag" "dist/$name"
    fi
done < "$RUNNER_TEMP/reviewed"

gh api --paginate "$release_url/assets" |
    jq -er '.[] | (.digest | sub("^sha256:"; "")) + "  " + .name' > "$RUNNER_TEMP/uploaded"
sort "$RUNNER_TEMP/uploaded" "$RUNNER_TEMP/reused" > "$RUNNER_TEMP/available"
diff -u "$RUNNER_TEMP/reviewed" "$RUNNER_TEMP/available"
if [[ "$draft" == true ]]; then
    gh release edit "$tag" --draft=false --prerelease=false --notes-file "$notes"
fi
