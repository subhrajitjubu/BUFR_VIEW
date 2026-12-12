# Builds NCEPLIBS-bufr and the satwnd decoder on Windows (MinGW gfortran + cmake).
# Usage: powershell -ExecutionPolicy Bypass -File pipeline\build_bufr.ps1

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$pipe = $PSScriptRoot
$work = Join-Path $pipe '.build'
$src = Join-Path $work 'NCEPLIBS-bufr'
$build = Join-Path $work 'build'
$install = Join-Path $work 'install'
$bin = Join-Path $pipe 'bin'
$share = Join-Path $pipe 'share\bufr-tables'

New-Item -ItemType Directory -Force -Path $work, $bin, $share | Out-Null

# Pinned so CI builds the exact library version the decoders were verified against.
$BUFR_SHA = 'a48a6fb669fb5652520b9e7d1a70cf64f4686ec3'
if (-not (Test-Path (Join-Path $src 'CMakeLists.txt'))) {
    git clone --depth 1 https://github.com/NOAA-EMC/NCEPLIBS-bufr.git $src
}
git -C $src fetch --depth 1 origin $BUFR_SHA
git -C $src checkout -q $BUFR_SHA

# Windows cannot create symlinks without privilege; copy the tables instead.
$tablesCM = Join-Path $src 'tables\CMakeLists.txt'
$content = Get-Content $tablesCM -Raw
if ($content -match 'create_symlink') {
    $content = $content.Replace('create_symlink', 'copy_if_different')
    Set-Content -Path $tablesCM -Value $content -Encoding UTF8
}

cmake -S $src -B $build -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF -DCMAKE_INSTALL_PREFIX=$install
cmake --build $build -j 8

# Only the table versions this feed uses: WMO master 36 + NCEP local 0-7-1.
foreach ($name in @('TableB_STD_0_36', 'TableD_STD_0_36', 'CodeFlag_STD_0_36',
                    'TableB_LOC_0_7_1', 'TableD_LOC_0_7_1', 'CodeFlag_LOC_0_7_1')) {
    Copy-Item (Join-Path $build "tables\bufrtab.$name") (Join-Path $share "bufrtab.$name") -Force
}

gfortran -O2 -std=legacy -ffixed-line-length-none -o (Join-Path $bin 'dump_satwnd.exe') `
    (Join-Path $pipe 'dump_satwnd.f') `
    "-I$(Join-Path $build 'src')" `
    (Join-Path $build 'src\libbufr_4.a')

gfortran -O2 -std=legacy -ffixed-line-length-none -o (Join-Path $bin 'dump_obs.exe') `
    (Join-Path $pipe 'dump_obs.f') `
    "-I$(Join-Path $build 'src')" `
    (Join-Path $build 'src\libbufr_4.a')

Write-Host "decoders: $bin\dump_satwnd.exe, $bin\dump_obs.exe"
Write-Host "tables : $share"
