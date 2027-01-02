<#
.SYNOPSIS
    Offline mirror of .github/workflows/ci.yml (Windows PowerShell 5.1 compatible).

.DESCRIPTION
    Runs the full CI matrix locally BEFORE any git push so cloud runners and notification
    emails are never wasted on red runs:
      1. uv sync --locked --extra dev --extra audit (exact CI dependency set)
      2. ruff check . & ruff format --check .
      3. cargo test --locked & cargo build --release --locked (crates/samurai-core)
      4. SAMURAI_REQUIRE_NATIVE=1 uv run pytest (across requested Python versions)
      5. SAMURAI_DISABLE_NATIVE=1 equivalence pytest
      6. uv run --extra audit selfaware run absender_pruefen
      7. uv build, selfaware doctor --offline, selfaware replay
      8. 32-bit i686-pc-windows-msvc build + cargo test for crates/samurai-kern
      9. Optional WSL Ubuntu Linux pass (-IncludeWsl)

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools/run_ci_local.ps1
    powershell -ExecutionPolicy Bypass -File tools/run_ci_local.ps1 -PythonVersions 3.11,3.14 -IncludeWsl
#>
[CmdletBinding()]
param(
    [string[]]$PythonVersions = @('3.11'),
    [switch]$IncludeWsl,
    [string]$WslDistro = 'Ubuntu-24.04',
    [string]$VillageStudioPath = '',
    [switch]$SkipKern32,
    [switch]$Quick
)

$ErrorActionPreference = 'Stop'
$PythonVersions = @($PythonVersions | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

function Invoke-Step {
    param(
        [string]$Label,
        [scriptblock]$Action
    )
    Write-Host "`n=== $Label ===" -ForegroundColor Cyan
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    & $Action
    $code = $LASTEXITCODE
    $sw.Stop()
    if ($code -ne 0) {
        throw "FAILED ($code) after $([math]::Round($sw.Elapsed.TotalSeconds, 1))s: $Label"
    }
    Write-Host "PASS ($([math]::Round($sw.Elapsed.TotalSeconds, 1))s): $Label" -ForegroundColor Green
}

if (-not $VillageStudioPath) {
    if ($env:SELFAWARE_VILLAGE_STUDIO_PATH) {
        $VillageStudioPath = $env:SELFAWARE_VILLAGE_STUDIO_PATH
    } else {
        $sibling = Join-Path (Split-Path $RepoRoot -Parent) 'VillageStudio'
        if (Test-Path $sibling) {
            $VillageStudioPath = $sibling
        }
    }
}
if ($VillageStudioPath) {
    $env:SELFAWARE_VILLAGE_STUDIO_PATH = $VillageStudioPath
    Write-Host "Using SELFAWARE_VILLAGE_STUDIO_PATH=$VillageStudioPath"
}

Push-Location $RepoRoot
try {
    $isSparseData = $false
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $sparseOut = & git sparse-checkout list 2>$null
        $sparseRc = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prevEap
    }
    if ($sparseRc -eq 0 -and ($sparseOut -contains '!/data/')) {
        $isSparseData = $true
        Write-Host 'Detected sparse-checkout (!/data/): verifying docs/relocations.json via git ls-tree + check-attr.' -ForegroundColor Yellow
        Invoke-Step 'Verify docs/relocations.json manifest against git HEAD' {
            @'
import json, pathlib, subprocess
m = json.loads(pathlib.Path("docs/relocations.json").read_text(encoding="utf-8"))
immutable = [e["new"] for e in m["files"] if not e["content_changed"]]
attrs = subprocess.run(["git", "check-attr", "text", "--stdin"], input="\n".join(immutable) + "\n", text=True, capture_output=True, check=True)
assert all(l.endswith(": unset") for l in attrs.stdout.splitlines()), "git check-attr text failed"
head_files = set(subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "HEAD"], text=True).splitlines())
assert not [e["new"] for e in m["files"] if not e.get("entfernt") and e["new"] not in head_files]
assert not [e["old"] for e in m["files"] if e["old"] in head_files]
assert not [e["new"] for e in m["files"] if e.get("entfernt") and e["new"] in head_files]
print(f"relocations.json OK ({len(m['files'])} entries verified against HEAD)")
'@ | python -
        }
    }

    Invoke-Step 'Rust samurai-core unit tests (locked)' {
        cargo test --locked --manifest-path crates/samurai-core/Cargo.toml
    }
    Invoke-Step 'Rust samurai-core release build (locked)' {
        cargo build --release --locked --manifest-path crates/samurai-core/Cargo.toml
    }

    foreach ($pyVer in $PythonVersions) {
        $venvDir = if ($pyVer -eq '3.11') {
            Join-Path $RepoRoot '.venv'
        } else {
            Join-Path $env:TEMP ("samurai-ci-win-venv-" + ($pyVer -replace '[^0-9A-Za-z]', ''))
        }

        $prevVenv = $env:UV_PROJECT_ENVIRONMENT
        $env:UV_PROJECT_ENVIRONMENT = $venvDir
        try {
            Invoke-Step "uv sync --python $pyVer --locked --extra dev --extra audit" {
                uv sync --python $pyVer --locked --extra dev --extra audit
            }
            if ($pyVer -eq $PythonVersions[0]) {
                Invoke-Step "ruff check . (Python $pyVer)" {
                    uv run --python $pyVer ruff check .
                }
                Invoke-Step "ruff format --check . (Python $pyVer)" {
                    uv run --python $pyVer ruff format --check .
                }
            }

            $prevReq = $env:SAMURAI_REQUIRE_NATIVE
            $prevDis = $env:SAMURAI_DISABLE_NATIVE
            try {
                $env:SAMURAI_REQUIRE_NATIVE = '1'
                Remove-Item Env:SAMURAI_DISABLE_NATIVE -ErrorAction SilentlyContinue
                if ($Quick) {
                    Invoke-Step "pytest quick native check (Python $pyVer)" {
                        uv run --python $pyVer pytest -q --durations=10 `
                            tests/test_end_to_end_vertical_slice.py `
                            tests/test_framework_contracts.py `
                            tests/test_time_values_only_sink.py `
                            tests/test_shc_commands_wait_for_signs.py `
                            tests/test_no_fixed_waits.py `
                            tests/test_english_progress.py `
                            tests/test_rust_native_equivalence.py `
                            tests/test_ucp_series_and_league.py `
                            tests/test_astra_doctrine_mind_author_league.py `
                            tests/test_wave11_council_mind_siege_ledger.py `
                            tests/test_wave11_tactics_perf_riders_combat.py `
                            tests/test_wave11_runtime_transactions_authoring_frozen.py `
                            tests/test_wave12_ssot_authoring.py `
                            tests/test_wave12_mind_combat_eco_perf.py `
                            tests/test_wave12_league_eye_native.py `
                            tests/test_wave12_runtime_integration_and_contracts.py `
                            tests/test_wave13_league_ssot_toolkit.py `
                            tests/test_wave13_bridge_eye_kern.py `
                            tests/test_wave13_strategy_perf_garrison.py `
                            tests/test_wave13_runtime_and_creator.py
                    }
                } else {
                    Invoke-Step "pytest FULL suite native-required (Python $pyVer)" {
                        if ($isSparseData) {
                            uv run --python $pyVer pytest -q --durations=15 --tb=short -k "not test_relocation_manifest_preserves_research_and_removes_old_paths"
                        } else {
                            uv run --python $pyVer pytest -q --durations=15 --tb=short
                        }
                    }
                }

                Remove-Item Env:SAMURAI_REQUIRE_NATIVE -ErrorAction SilentlyContinue
                $env:SAMURAI_DISABLE_NATIVE = '1'
                Invoke-Step "pytest native-disabled equivalence (Python $pyVer)" {
                    uv run --python $pyVer pytest -q tests/test_rust_native_equivalence.py tests/test_brain_perf_equivalence.py
                }
            } finally {
                if ($null -eq $prevReq) { Remove-Item Env:SAMURAI_REQUIRE_NATIVE -ErrorAction SilentlyContinue } else { $env:SAMURAI_REQUIRE_NATIVE = $prevReq }
                if ($null -eq $prevDis) { Remove-Item Env:SAMURAI_DISABLE_NATIVE -ErrorAction SilentlyContinue } else { $env:SAMURAI_DISABLE_NATIVE = $prevDis }
            }

            Invoke-Step "absender_pruefen (Python $pyVer)" {
                uv run --python $pyVer --extra audit selfaware run absender_pruefen
            }
            if ($pyVer -eq $PythonVersions[0]) {
                Invoke-Step "uv build (Python $pyVer)" {
                    uv build
                }
                Invoke-Step "selfaware doctor --offline (Python $pyVer)" {
                    uv run --python $pyVer selfaware doctor --offline
                }
                Invoke-Step "selfaware replay fixture (Python $pyVer)" {
                    uv run --python $pyVer selfaware replay tests/fixtures/legacy_sample.jsonl
                }
            }
        } finally {
            if ($null -eq $prevVenv) { Remove-Item Env:UV_PROJECT_ENVIRONMENT -ErrorAction SilentlyContinue } else { $env:UV_PROJECT_ENVIRONMENT = $prevVenv }
        }
    }

    if (-not $SkipKern32) {
        Invoke-Step 'Rust samurai-kern 32-bit i686 release build (locked)' {
            cargo build --locked --release --target i686-pc-windows-msvc --manifest-path crates/samurai-kern/Cargo.toml
        }
        Invoke-Step 'Rust samurai-kern unit tests (locked)' {
            cargo test --locked --manifest-path crates/samurai-kern/Cargo.toml
        }
    }

    if ($IncludeWsl) {
        $toWslPath = {
            param([string]$WinPath)
            if (-not $WinPath) { return '' }
            $p = [regex]::Replace(
                $WinPath,
                '^([A-Za-z]):',
                { param($m) '/mnt/' + $m.Groups[1].Value.ToLowerInvariant() }
            )
            return ($p -replace '\\', '/')
        }
        $wslRepo = & $toWslPath $RepoRoot
        $wslVs = & $toWslPath $VillageStudioPath
        $pyList = ($PythonVersions -join ' ')
        $quickFlag = if ($Quick) { '1' } else { '0' }

        $sparseFlag = if ($isSparseData) { '1' } else { '0' }
        Invoke-Step "WSL Linux ($WslDistro) CI mirror (Python: $pyList)" {
            $script = @"
set -euo pipefail
export PATH="`$HOME/.local/bin:`$HOME/.cargo/bin:`$PATH"
if [ ! -x /tmp/uv0129-venv/bin/uv ]; then
  (cd /tmp && uv venv /tmp/uv0129-venv && uv pip install --python /tmp/uv0129-venv/bin/python uv==0.12.9)
fi
UV="/tmp/uv0129-venv/bin/uv"
export CARGO_TARGET_DIR="/tmp/samurai-core-linux-target"
export PYTHONDONTWRITEBYTECODE=1
export SELFAWARE_VILLAGE_STUDIO_PATH="$wslVs"

# Build a fast native-Linux git repo mirror in /tmp so Linux git works cleanly even when
# the Windows checkout is a git worktree pointing to a drive-letter gitdir.
MIRROR="/tmp/samurai-ci-linux-mirror"
rm -rf "`$MIRROR"
mkdir -p "`$MIRROR"
tar -C "$wslRepo" --exclude=.git --exclude=.venv --exclude=dist --exclude=crates/samurai-core/target --exclude=crates/samurai-kern/target --exclude=__pycache__ --exclude=.pytest_cache -cf - . | tar -C "`$MIRROR" -xf -
git -C "`$MIRROR" init -q
git -C "`$MIRROR" config user.email "ci-local@example.invalid"
git -C "`$MIRROR" config user.name "Local CI"
git -C "`$MIRROR" remote add origin https://github.com/DanielFleger/Selfaware-AI.git
git -C "`$MIRROR" add -A
git -C "`$MIRROR" commit -q -m "local-ci-snapshot"

cd "`$MIRROR"
cargo test --locked --manifest-path crates/samurai-core/Cargo.toml
cargo build --release --locked --manifest-path crates/samurai-core/Cargo.toml
export SAMURAI_CORE_DLL="`$CARGO_TARGET_DIR/release/libsamurai_core.so"
for py in $pyList; do
  tag=`$(echo "`$py" | tr -cd '0-9A-Za-z')
  export UV_PROJECT_ENVIRONMENT="/tmp/samurai-linux-venv-`$tag"
  `$UV sync --python "`$py" --locked --extra dev --extra audit
  export SAMURAI_REQUIRE_NATIVE=1
  unset SAMURAI_DISABLE_NATIVE || true
  if [ "$quickFlag" = "1" ]; then
    `$UV run --python "`$py" pytest -p no:cacheprovider -q --durations=10 \
      tests/test_end_to_end_vertical_slice.py \
      tests/test_framework_contracts.py \
      tests/test_time_values_only_sink.py \
      tests/test_shc_commands_wait_for_signs.py \
      tests/test_no_fixed_waits.py \
      tests/test_english_progress.py \
      tests/test_rust_native_equivalence.py \
      tests/test_ucp_series_and_league.py \
      tests/test_astra_doctrine_mind_author_league.py \
      tests/test_wave11_council_mind_siege_ledger.py \
      tests/test_wave11_tactics_perf_riders_combat.py \
      tests/test_wave11_runtime_transactions_authoring_frozen.py \
      tests/test_wave12_ssot_authoring.py \
      tests/test_wave12_mind_combat_eco_perf.py \
      tests/test_wave12_league_eye_native.py \
      tests/test_wave12_runtime_integration_and_contracts.py \
      tests/test_wave13_league_ssot_toolkit.py \
      tests/test_wave13_bridge_eye_kern.py \
      tests/test_wave13_strategy_perf_garrison.py \
      tests/test_wave13_runtime_and_creator.py
  elif [ "$sparseFlag" = "1" ]; then
    `$UV run --python "`$py" pytest -p no:cacheprovider -q --durations=15 --tb=short -k "not test_relocation_manifest_preserves_research_and_removes_old_paths"
  else
    `$UV run --python "`$py" pytest -p no:cacheprovider -q --durations=15 --tb=short
  fi
  unset SAMURAI_REQUIRE_NATIVE || true
  export SAMURAI_DISABLE_NATIVE=1
  `$UV run --python "`$py" pytest -p no:cacheprovider -q tests/test_rust_native_equivalence.py tests/test_brain_perf_equivalence.py
  unset SAMURAI_DISABLE_NATIVE || true
  `$UV run --python "`$py" --extra audit selfaware run absender_pruefen
  `$UV run --python "`$py" selfaware doctor --offline
  `$UV run --python "`$py" selfaware replay tests/fixtures/legacy_sample.jsonl
done
"@
            $script | wsl -d $WslDistro -- bash -c "tr -d '\r' | bash -s"
        }
    }

    Write-Host "`nALL OFFLINE CI CHECKS PASSED." -ForegroundColor Green
} finally {
    Pop-Location
}
