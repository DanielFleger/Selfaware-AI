<#
.SYNOPSIS
    Offline local mirror of .github/workflows/ci.yml (Windows PowerShell 5.1 compatible).

.DESCRIPTION
    Runs the project's offline CI checks locally BEFORE any git push so cloud runners
    and notification emails are only used when triggered manually on demand:
      1. uv sync --locked --extra dev --extra audit (exact CI dependency set)
      2. Sparse-checkout verification of docs/relocations.json against git HEAD (when active)
      3. ruff check . & ruff format --check (src, tools, and branch-changed .py files; -FormatAll checks full repo)
      4. Optional Rust crates/samurai-core tests and release build (when present)
      5. pytest (fast core subset with -Quick, or the full offline suite by default)
      6. uv run --extra audit selfaware run absender_pruefen
      7. uv build, selfaware doctor --offline, and selfaware replay
      8. 32-bit i686-pc-windows-msvc release build + unit tests for crates/samurai-kern
      9. Optional WSL Ubuntu Linux pass (-IncludeWsl)

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File tools/run_ci_local.ps1 -Quick
    powershell -NoProfile -ExecutionPolicy Bypass -File tools/run_ci_local.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File tools/run_ci_local.ps1 -FormatAll
    powershell -NoProfile -ExecutionPolicy Bypass -File tools/run_ci_local.ps1 -PythonVersions 3.11,3.14 -IncludeWsl
#>
[CmdletBinding()]
param(
    [string[]]$PythonVersions = @('3.11'),
    [switch]$IncludeWsl,
    [string]$WslDistro = 'Ubuntu-24.04',
    [string]$VillageStudioPath = '',
    [switch]$SkipKern32,
    [switch]$Quick,
    [switch]$FormatAll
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
        $candidates = @(
            (Join-Path (Split-Path $RepoRoot -Parent) 'VillageStudio'),
            (Join-Path $RepoRoot 'ci-deps\VillageStudio')
        )
        foreach ($candidate in $candidates) {
            if (Test-Path $candidate) {
                $VillageStudioPath = $candidate
                break
            }
        }
    }
}
if ($VillageStudioPath) {
    $env:SELFAWARE_VILLAGE_STUDIO_PATH = $VillageStudioPath
    Write-Host "Using SELFAWARE_VILLAGE_STUDIO_PATH=$VillageStudioPath"
}

$quickTestCandidates = @(
    'tests/test_architecture.py',
    'tests/test_organization.py',
    'tests/test_runtime.py',
    'tests/test_replay.py',
    'tests/test_execution.py',
    'tests/test_domain.py',
    'tests/test_time_values_only_sink.py',
    'tests/test_shc_commands_wait_for_signs.py',
    'tests/test_no_fixed_waits.py',
    'tests/test_english_progress.py',
    'tests/test_kern_fairness.py',
    'tests/test_brain_situation.py',
    'tests/test_brain_economy.py',
    'tests/test_brain_castle.py',
    'tests/test_brain_battle.py',
    'tests/test_rust_native_equivalence.py',
    'tests/test_saladin_replay.py',
    'tests/test_brain_perf_equivalence.py'
)

$nativeEquivCandidates = @(
    'tests/test_rust_native_equivalence.py',
    'tests/test_saladin_replay.py',
    'tests/test_brain_perf_equivalence.py'
)

# Small tracked data/research fixtures read by offline tests when running full pytest
# in a sparse checkout (!/data/). Temporarily materialized from git HEAD only if missing,
# then removed cleanly in finally. Never touches partie_freigabe.json or existing files.
$sparseDataFixtures = @(
    'data/research/angriff_raten.json',
    'data/research/arbeiter_modell_20261117.json',
    'data/research/auge_plan/feldliste_gehirn.csv',
    'data/research/auge_plan/lauf_s_20261103/spielwerte_gemessen.json',
    'data/research/datenordner.json',
    'data/research/editor_duell_20261018_124700.jsonl',
    'data/research/editor_duell_20261018_124723.jsonl',
    'data/research/eichung_je_art.json',
    'data/research/enums_einheit_gebaeude.txt',
    'data/research/eroeffnung_plan_Lobby_sp2_bf_146_272.json',
    'data/research/gebaeude_arbeit.json',
    'data/research/gebaeude_leben.json',
    'data/research/gebaeude_werte_gold.json',
    'data/research/hangtempo_20261122/hang_modell_pruefung.txt',
    'data/research/lagen_belegt.json',
    'data/research/lagerwege_20261129.txt',
    'data/research/lauf_streuung_20261113.json',
    'data/research/lord_kampfwerte.json',
    'data/research/nahkampf_raten.json',
    'data/research/raid_eichung.json',
    'data/research/schussrate_editor.json',
    'data/research/sichtformel_20261122/hoehentabelle_speicher.txt',
    'data/research/spielwerte_gold_20261117.json',
    'data/research/stapel_20261122/ergebnis_einzeln.jsonl',
    'data/research/stapel_20261122/ergebnis_einzeln2.jsonl',
    'data/research/stapel_20261122/ergebnis_einzeln3.jsonl',
    'data/research/stapel_20261122/ergebnis_grenze.jsonl',
    'data/research/start_Lobby_sp2_bf_146_272.json',
    'data/research/start_Lobby_sp2_bf_146_272_platz_apfel.txt',
    'data/research/start_Lobby_sp2_bf_146_272_platz_speicher.txt',
    'data/research/stufe1_messung_20261129/reihe/vorhersage.json',
    'data/research/stufe1_messung_20261129/suche/top1.json',
    'data/research/stufe1_messung_20261129/suche_seed2/top1.json',
    'data/research/stufe1_messung_20261129/suche_seed3/top1.json',
    'data/research/stufe1_messung_20261129/volle_suche_seed2/best.json',
    'data/research/treffer_je_art.json',
    'data/research/vorstoss_1108b_200_i1_konsole.txt'
)

$createdSparseFiles = @()
$createdSparseDirs = @()
$sparseFixturesMaterialized = $false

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
        Write-Host 'Detected sparse-checkout (!/data/): docs/relocations.json will be verified against git HEAD.' -ForegroundColor Yellow
    }

    $hasSamuraiCore = Test-Path (Join-Path $RepoRoot 'crates\samurai-core\Cargo.toml')
    if ($hasSamuraiCore) {
        Invoke-Step 'Rust samurai-core unit tests (locked)' {
            cargo test --locked --manifest-path crates/samurai-core/Cargo.toml
        }
        Invoke-Step 'Rust samurai-core release build (locked)' {
            cargo build --release --locked --manifest-path crates/samurai-core/Cargo.toml
        }
    } else {
        Write-Host 'Skipping optional crates/samurai-core checks (crate not present on this branch).' -ForegroundColor Yellow
    }

    $quickTests = @($quickTestCandidates | Where-Object { Test-Path (Join-Path $RepoRoot $_) })
    if ((-not $isSparseData) -and (Test-Path (Join-Path $RepoRoot 'tests\test_kern_leitung.py'))) {
        $quickTests += 'tests/test_kern_leitung.py'
    }
    $nativeEquivTests = @($nativeEquivCandidates | Where-Object { Test-Path (Join-Path $RepoRoot $_) })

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
                if ($isSparseData) {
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
'@ | uv run --python $pyVer python -
                    }
                }

                Invoke-Step "ruff check . (Python $pyVer)" {
                    uv run --python $pyVer ruff check .
                }
                if ($FormatAll) {
                    Invoke-Step "ruff format --check . (Python $pyVer)" {
                        uv run --python $pyVer ruff format --check .
                    }
                } else {
                    $formatTargets = @()
                    foreach ($defaultDir in @('src', 'tools')) {
                        if (Test-Path (Join-Path $RepoRoot $defaultDir)) {
                            $formatTargets += $defaultDir
                        }
                    }
                    $prevFmtEap = $ErrorActionPreference
                    $ErrorActionPreference = 'Continue'
                    try {
                        $candidatePy = @()
                        $hasOriginMain = & git rev-parse --verify --quiet origin/main 2>$null
                        if ($LASTEXITCODE -eq 0 -and $hasOriginMain) {
                            $branchPy = @(& git -c core.quotepath=false diff --name-only origin/main...HEAD -- '*.py' 2>$null)
                            if ($LASTEXITCODE -eq 0) {
                                $candidatePy += $branchPy
                            }
                        }
                        $worktreePy = @(& git -c core.quotepath=false diff --name-only HEAD -- '*.py' 2>$null)
                        if ($LASTEXITCODE -eq 0) {
                            $candidatePy += $worktreePy
                        }
                        $untrackedPy = @(& git -c core.quotepath=false ls-files --others --exclude-standard -- '*.py' 2>$null)
                        if ($LASTEXITCODE -eq 0) {
                            $candidatePy += $untrackedPy
                        }
                        foreach ($f in $candidatePy) {
                            if (-not $f) { continue }
                            $norm = $f.Trim()
                            if (-not $norm) { continue }
                            if ($norm -match '^(src|tools)[/\\]') { continue }
                            if ((Test-Path (Join-Path $RepoRoot $norm)) -and ($formatTargets -notcontains $norm)) {
                                $formatTargets += $norm
                            }
                        }
                    } finally {
                        $ErrorActionPreference = $prevFmtEap
                    }
                    Invoke-Step "ruff format --check (src, tools, and branch-changed .py files; Python $pyVer)" {
                        uv run --python $pyVer ruff format --check @formatTargets
                    }
                }
            }

            if ($isSparseData -and (-not $Quick) -and (-not $sparseFixturesMaterialized)) {
                Invoke-Step 'Materialize temporary sparse-checkout data/research test fixtures from git HEAD' {
                    $fixtureJson = ConvertTo-Json -InputObject @($sparseDataFixtures) -Compress
                    $env:SAMURAI_SPARSE_FIXTURES_JSON = $fixtureJson
                    try {
                        $manifestJson = @'
import json, os, pathlib, subprocess

root = pathlib.Path.cwd()
requested = json.loads(os.environ["SAMURAI_SPARSE_FIXTURES_JSON"])
missing = []
for rel in requested:
    if "partie_freigabe" in rel.lower():
        continue
    dest = root / rel
    if not dest.exists():
        missing.append(rel)

created_files = []
created_dirs = []
created_dir_set = set()

if missing:
    proc = subprocess.Popen(
        ["git", "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        cwd=str(root),
    )
    assert proc.stdin is not None and proc.stdout is not None
    for rel in missing:
        proc.stdin.write(f"HEAD:{rel}\n".encode("utf-8"))
    proc.stdin.close()
    for rel in missing:
        header = proc.stdout.readline().decode("utf-8", errors="replace").strip()
        parts = header.split()
        if len(parts) < 3 or parts[1] != "blob":
            continue
        size = int(parts[2])
        data = proc.stdout.read(size)
        proc.stdout.read(1)  # trailing LF
        dest = root / rel
        # Track newly created parent directories under repo root
        to_make = []
        cur = dest.parent
        while cur != root and not cur.exists():
            to_make.append(cur)
            cur = cur.parent
        for d in reversed(to_make):
            d.mkdir(exist_ok=True)
            ds = str(d)
            if ds not in created_dir_set:
                created_dir_set.add(ds)
                created_dirs.append(ds)
        dest.write_bytes(data)
        created_files.append(str(dest))
    proc.wait()
    if proc.returncode != 0:
        raise SystemExit(proc.returncode)

print(json.dumps({"files": created_files, "dirs": created_dirs}))
'@ | uv run --python $pyVer python -
                        if ($LASTEXITCODE -ne 0) {
                            return
                        }
                        $manifestLine = @($manifestJson) | Where-Object { $_ -and $_.Trim().StartsWith('{') } | Select-Object -Last 1
                        $parsed = $manifestLine | ConvertFrom-Json
                        $script:createdSparseFiles = @($parsed.files)
                        $script:createdSparseDirs = @($parsed.dirs)
                        $script:sparseFixturesMaterialized = $true
                        Write-Host "Materialized $($script:createdSparseFiles.Count) temporary fixture file(s) from HEAD (will clean up automatically)."
                    } finally {
                        Remove-Item Env:SAMURAI_SPARSE_FIXTURES_JSON -ErrorAction SilentlyContinue
                    }
                }
            }

            $prevReq = $env:SAMURAI_REQUIRE_NATIVE
            $prevDis = $env:SAMURAI_DISABLE_NATIVE
            try {
                if ($hasSamuraiCore) {
                    $env:SAMURAI_REQUIRE_NATIVE = '1'
                    Remove-Item Env:SAMURAI_DISABLE_NATIVE -ErrorAction SilentlyContinue
                }

                if ($Quick) {
                    $quickLabel = if ($hasSamuraiCore) { "pytest quick core + native check (Python $pyVer)" } else { "pytest quick core check (Python $pyVer)" }
                    Invoke-Step $quickLabel {
                        if ($isSparseData) {
                            uv run --python $pyVer pytest -q --durations=10 -k "not test_relocation_manifest_preserves_research_and_removes_old_paths" @quickTests
                        } else {
                            uv run --python $pyVer pytest -q --durations=10 @quickTests
                        }
                    }
                } else {
                    $fullLabel = if ($hasSamuraiCore) { "pytest full suite native-required (Python $pyVer)" } else { "pytest full offline suite (Python $pyVer)" }
                    Invoke-Step $fullLabel {
                        if ($isSparseData) {
                            uv run --python $pyVer pytest -q --durations=15 --tb=short -k "not test_relocation_manifest_preserves_research_and_removes_old_paths"
                        } else {
                            uv run --python $pyVer pytest -q --durations=15 --tb=short
                        }
                    }
                }

                if ($hasSamuraiCore -and $nativeEquivTests.Count -gt 0) {
                    Remove-Item Env:SAMURAI_REQUIRE_NATIVE -ErrorAction SilentlyContinue
                    $env:SAMURAI_DISABLE_NATIVE = '1'
                    Invoke-Step "pytest native-disabled equivalence (Python $pyVer)" {
                        uv run --python $pyVer pytest -q @nativeEquivTests
                    }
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
        $quickArgStr = ($quickTests -join ' ')
        $equivArgStr = ($nativeEquivTests -join ' ')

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
HAS_CORE=0
if [ -f crates/samurai-core/Cargo.toml ]; then
  HAS_CORE=1
  cargo test --locked --manifest-path crates/samurai-core/Cargo.toml
  cargo build --release --locked --manifest-path crates/samurai-core/Cargo.toml
  export SAMURAI_CORE_DLL="`$CARGO_TARGET_DIR/release/libsamurai_core.so"
fi

for py in $pyList; do
  tag=`$(echo "`$py" | tr -cd '0-9A-Za-z')
  export UV_PROJECT_ENVIRONMENT="/tmp/samurai-linux-venv-`$tag"
  `$UV sync --python "`$py" --locked --extra dev --extra audit
  if [ "`$HAS_CORE" = "1" ]; then
    export SAMURAI_REQUIRE_NATIVE=1
    unset SAMURAI_DISABLE_NATIVE || true
  fi
  if [ "$quickFlag" = "1" ]; then
    if [ "$sparseFlag" = "1" ]; then
      `$UV run --python "`$py" pytest -p no:cacheprovider -q --durations=10 -k "not test_relocation_manifest_preserves_research_and_removes_old_paths" $quickArgStr
    else
      `$UV run --python "`$py" pytest -p no:cacheprovider -q --durations=10 $quickArgStr
    fi
  elif [ "$sparseFlag" = "1" ]; then
    `$UV run --python "`$py" pytest -p no:cacheprovider -q --durations=15 --tb=short -k "not test_relocation_manifest_preserves_research_and_removes_old_paths"
  else
    `$UV run --python "`$py" pytest -p no:cacheprovider -q --durations=15 --tb=short
  fi
  if [ "`$HAS_CORE" = "1" ] && [ -n "$equivArgStr" ]; then
    unset SAMURAI_REQUIRE_NATIVE || true
    export SAMURAI_DISABLE_NATIVE=1
    `$UV run --python "`$py" pytest -p no:cacheprovider -q $equivArgStr
    unset SAMURAI_DISABLE_NATIVE || true
  fi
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
    foreach ($f in $createdSparseFiles) {
        if ($f -and (Test-Path $f)) {
            Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue
        }
    }
    if ($createdSparseDirs.Count -gt 0) {
        for ($i = $createdSparseDirs.Count - 1; $i -ge 0; $i--) {
            $d = $createdSparseDirs[$i]
            if ($d -and (Test-Path $d)) {
                $remaining = @(Get-ChildItem -LiteralPath $d -Force -ErrorAction SilentlyContinue)
                if ($remaining.Count -eq 0) {
                    Remove-Item -LiteralPath $d -Force -ErrorAction SilentlyContinue
                }
            }
        }
    }
    Pop-Location
}
