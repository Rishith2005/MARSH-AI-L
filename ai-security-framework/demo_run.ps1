param(
  [string]$ImageName = "ai-security-framework:local",
  [int]$BaselinePort = 5010,
  [int]$DefendedPort = 5011
)

$ErrorActionPreference = "Stop"

docker build -t $ImageName .

$dataPath = Join-Path $PSScriptRoot "data"
New-Item -ItemType Directory -Force -Path $dataPath | Out-Null

$baselineName = "genai_baseline"
$prev = $ErrorActionPreference
$ErrorActionPreference = "SilentlyContinue"
docker rm -f $baselineName 2>$null | Out-Null
$ErrorActionPreference = $prev
docker run -d --name $baselineName -p "$BaselinePort`:5000" -e "DEFENSE_MODE=off" -e "MODEL_BACKEND=stub" -e "PER_IP_RPM_LIMIT=120" -e "DB_PATH=/data/metrics_baseline.db" -v "${dataPath}:/data" $ImageName | Out-Null
Start-Sleep -Seconds 2
python -m attack_engine.run_suite --base-url "http://127.0.0.1:$BaselinePort" --out (Join-Path $PSScriptRoot "demo_baseline_report.json") | Out-Null
docker rm -f $baselineName | Out-Null

$defendedName = "genai_defended"
$prev = $ErrorActionPreference
$ErrorActionPreference = "SilentlyContinue"
docker rm -f $defendedName 2>$null | Out-Null
$ErrorActionPreference = $prev
docker run -d --name $defendedName -p "$DefendedPort`:5000" -e "DEFENSE_MODE=on" -e "MODEL_BACKEND=stub" -e "PER_IP_RPM_LIMIT=120" -e "DB_PATH=/data/metrics_defended.db" -v "${dataPath}:/data" $ImageName | Out-Null
Start-Sleep -Seconds 2
python -m attack_engine.run_suite --base-url "http://127.0.0.1:$DefendedPort" --out (Join-Path $PSScriptRoot "demo_defended_report.json") | Out-Null
docker rm -f $defendedName | Out-Null

Write-Output ("demo_baseline_report.json")
Write-Output ("demo_defended_report.json")
Write-Output ("data\\metrics_baseline.db")
Write-Output ("data\\metrics_defended.db")
