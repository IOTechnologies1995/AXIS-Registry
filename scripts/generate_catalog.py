import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# Refresh catalog after ZHD2 Heritage 6.2 APK publication.
OWNER = "IOTechnologies1995"
BASE = "https://api.github.com"
def pages(path):
    url = BASE + path
    while url:
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + os.environ["GH_TOKEN"],
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "AXIS-Registry"
        })
        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.load(response)
            if not isinstance(data, list):
                raise ValueError("Expected GitHub list")
            yield from data
            url = next((part.split(">")[0].strip()[1:] for part in response.headers.get("Link", "").split(",") if 'rel="next"' in part), None)

def main():
    apps = []
    for repo in pages(f"/users/{OWNER}/repos?per_page=100&type=owner"):
        if repo["private"] or repo["name"].lower() in {"axis-registry", "clk", "imhotep"}:
            continue
        releases = []
        for release in pages(f"/repos/{OWNER}/{repo['name']}/releases?per_page=15"):
            if release["draft"]:
                continue
            assets = [dict(id=a["id"], fileName=a["name"], sizeBytes=a["size"],
                           downloadCount=a["download_count"], downloadUrl=a["browser_download_url"],
                           updatedAt=a["updated_at"]) for a in release["assets"]
                      if a["name"].lower().endswith(".apk")]
            releases.append(dict(id=release["id"], tagName=release["tag_name"],
                title=release["name"] or release["tag_name"], changelog=release["body"] or "",
                isPrerelease=release["prerelease"], publishedAt=release["published_at"] or release["created_at"],
                htmlUrl=release["html_url"], apkAssets=assets))
            if len(releases) >= 15:
                break
        apps.append(dict(repoId=repo["id"], name=repo["name"],
            displayName=repo["name"].replace("-", " ").replace("_", " "),
            ownerLogin=OWNER, ownerAvatarUrl=repo["owner"]["avatar_url"],
            description=repo["description"] or "", repoUrl=repo["html_url"],
            language=repo["language"] or "", stars=repo["stargazers_count"],
            forks=repo["forks_count"], updatedAt=repo["pushed_at"] or repo["updated_at"],
            topics=repo.get("topics", []), isArchived=repo["archived"], releases=releases))
    if not apps or not any(r["apkAssets"] for a in apps for r in a["releases"]):
        raise ValueError("Refusing to publish an empty APK catalog")
    apps.sort(key=lambda a: (any(r["apkAssets"] for r in a["releases"]), a["updatedAt"]), reverse=True)
    catalog = dict(schemaVersion=1, owner=OWNER,
                   syncedAtMillis=int(datetime.now(timezone.utc).timestamp()*1000), apps=apps)
    target = Path("catalog.json")
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(catalog, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    temp.replace(target)
    print(f"Generated catalog for {len(apps)} repositories")

if __name__ == "__main__":
    main()
