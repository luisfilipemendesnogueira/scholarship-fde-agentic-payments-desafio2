#!/usr/bin/env bash
# Publicação manual; não conectar este script a workflows ou ao Compose.
set -euo pipefail
cd "$(dirname "$0")/.."

app_id="${AMPLIFY_APP_ID:-dtj725jfv72oz}"
branch="${AMPLIFY_BRANCH:-main}"
profile="${AWS_PROFILE:-luisfilipe}"
region="${AWS_REGION:-us-east-1}"

if [[ "$(node --version)" != "v$(cat .nvmrc)" ]]; then
  echo "Ative a versão Node de .nvmrc antes de publicar." >&2
  exit 1
fi

npm --prefix frontend ci
npm --prefix frontend run check
npm --prefix frontend test
VITE_BUYER_API_URL=/api npm --prefix frontend run build

umask 077
work_dir="$(mktemp -d)"
trap 'rm -rf "$work_dir"' EXIT
python3 - "$work_dir/site.zip" <<'PY'
from pathlib import Path
import sys
import zipfile

root = Path("frontend/dist")
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(root.rglob("*")):
        if path.is_file():
            archive.write(path, path.relative_to(root))
PY

aws amplify create-deployment --app-id "$app_id" --branch-name "$branch" \
  --profile "$profile" --region "$region" > "$work_dir/deployment.json"
job_id="$(python3 - "$work_dir" <<'PY'
import json
from pathlib import Path
import sys
import urllib.request

root = Path(sys.argv[1])
deployment = json.loads((root / "deployment.json").read_text())
request = urllib.request.Request(
    deployment["zipUploadUrl"], data=(root / "site.zip").read_bytes(), method="PUT"
)
try:
    with urllib.request.urlopen(request, timeout=120) as response:
        response.read()
except Exception:
    raise SystemExit("Falha no upload. Confira o job antes de tentar publicar novamente.") from None
print(deployment["jobId"])
PY
)"
aws amplify start-deployment --app-id "$app_id" --branch-name "$branch" \
  --job-id "$job_id" --profile "$profile" --region "$region" \
  --query 'jobSummary.{jobId:jobId,status:status}'
echo "Acompanhe: aws amplify get-job --app-id $app_id --branch-name $branch --job-id $job_id --profile $profile --region $region --query job.summary.status"
