# JPype/JVM起動処理
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Optional, Sequence, Union

from .errors import JVMStartError


def _detect_java_major_version(jvm_path: str) -> Optional[int]:
    """JVM ライブラリパスから Java メジャーバージョンを検出する。

    libjvm.so / jvm.dll / libjvm.dylib の親ディレクトリを上へ辿り、
    最初に見つかった ``bin/java`` を ``-version`` で実行してバージョンを返す。
    Linux / Windows / macOS のいずれのディレクトリ構造にも対応する。

    Returns:
        メジャーバージョン (例: 25)、または検出失敗時は None。
    """
    path = Path(jvm_path).resolve()
    executable = "java.exe" if os.name == "nt" else "java"

    for parent in path.parents:
        java_bin = parent / "bin" / executable
        if not java_bin.is_file():
            continue

        try:
            result = subprocess.run(
                [str(java_bin), "-version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
        except Exception:
            continue

        version_output = result.stderr or result.stdout
        m = re.search(r'version "(\d+)', version_output)
        if m:
            return int(m.group(1))

    return None


def default_jar_path() -> Path:
    return Path(__file__).resolve().parent / "jars" / "1.8" / "nlp4j-localsearch.jar"


def extract_jar_contents(jar_path: Path) -> tuple[list[str], str]:
    """Extract nested JAR files and resources from a Jar-in-Jar file.

    Returns:
        (list of extracted .jar paths, path to the resources root directory)

    Nested .jar files are placed flat inside the temp directory.
    Files under ``resources/`` are extracted to the *root* of a separate
    resources temp directory so that ``getResourceAsStream("/filename.bin")``
    can find them on the classpath.
    """
    jars_dir = Path(tempfile.mkdtemp(prefix="nlp4j_jars_"))
    res_dir = Path(tempfile.mkdtemp(prefix="nlp4j_res_"))
    extracted_jars = []

    try:
        with zipfile.ZipFile(jar_path, 'r') as zip_ref:
            for file_info in zip_ref.filelist:
                name = file_info.filename

                # ネストした JAR → jars_dir 以下に展開
                if name.endswith('.jar'):
                    extracted_path = jars_dir / name
                    extracted_path.parent.mkdir(parents=True, exist_ok=True)
                    with zip_ref.open(name) as src, open(extracted_path, 'wb') as dst:
                        dst.write(src.read())
                    extracted_jars.append(str(extracted_path))

                # resources/ 内ファイル → res_dir のルート直下に展開
                # Java: getResourceAsStream("/opennlp-en-ud-ewt-tokens-1.3-2.5.4.bin")
                elif name.startswith('resources/') and not name.endswith('/'):
                    basename = Path(name).name
                    extracted_path = res_dir / basename
                    with zip_ref.open(name) as src, open(extracted_path, 'wb') as dst:
                        dst.write(src.read())

    except Exception as e:
        raise JVMStartError(f"Failed to extract JAR contents from {jar_path}") from e

    return extracted_jars, str(res_dir)


# Minimum Java major version required by the bundled JAR.
_REQUIRED_JAVA_MAJOR = 21


def _build_jvm_args(java_major: Optional[int], user_args: "list[str]") -> "list[str]":
    """JVM 起動引数を組み立てる。

    Args:
        java_major: 検出した Java メジャーバージョン (検出失敗時は None)。
        user_args:  ユーザーが ``ensure_jvm(jvm_args=...)`` で指定した引数リスト。

    Returns:
        ``jpype.startJVM()`` に渡す引数リスト。
    """
    args = list(user_args)

    # --- Lucene 10 Vector API ---
    # Lucene 10.x は JVM の Vector Incubator モジュールを利用して KNN 検索を高速化する。
    # このオプションを付与しないと起動時に警告が出るだけでなく、最適化が無効になる。
    # ベクトル検索の有無・embedding 設定の有無に関わらず、Lucene 10 を使う JVM 全体の
    # 設定として常に追加する。
    _VECTOR_MODULE_FLAG = "--add-modules=jdk.incubator.vector"
    if _VECTOR_MODULE_FLAG not in args:
        args.append(_VECTOR_MODULE_FLAG)

    # --- Java 24+ native access ---
    # JPype が JNI ネイティブライブラリをロードする際、Java 24 以降では
    # "restricted method" 警告が出る（将来バージョンではブロック予定）。
    # classpath 上の unnamed module に native access を明示的に許可する。
    _NATIVE_ACCESS_FLAG = "--enable-native-access=ALL-UNNAMED"
    if _NATIVE_ACCESS_FLAG not in args:
        if java_major is not None and java_major >= 24:
            args.append(_NATIVE_ACCESS_FLAG)

    return args


def ensure_jvm(
    classpath: Optional[Sequence[Union[str, Path]]] = None,
    jvm_args: Optional[Sequence[str]] = None,
) -> None:
    """JVM を起動する（未起動の場合のみ）。

    JVM はプロセス中で **最初の1回しか起動できません**。
    すでに起動済みの場合はすべての引数を無視して即 return します。
    したがって ``jvm_args`` でヒープサイズを変更したい場合は、
    プロセス内で **最初** に呼ばれるタイミング
    (最初の ``SearchEngine()`` / ``SearchEngine.open()`` 呼び出し時) に指定してください。

    例::

        engine = SearchEngine("ja", jvm_args=["-Xmx8g"])

    Args:
        classpath: 追加クラスパス。
        jvm_args:  JVM 起動引数 (例: ``["-Xmx8g"]``)。
                   JVM が既に起動済みの場合は無視されます。
    """
    try:
        import jpype
        import jpype.imports  # noqa: F401
    except ImportError as e:
        raise JVMStartError(
            "jpype1 is required. Install it with: pip install jpype1"
        ) from e

    if jpype.isJVMStarted():
        return

    # --- Java バージョン確認 ---
    # 必須バージョン未満の場合は明確なエラーを出す。
    # バージョン取得失敗時は続行し、JVM 起動時のエラーに委ねる。
    java_major: Optional[int] = None
    try:
        jvm_path = jpype.getDefaultJVMPath()
        java_major = _detect_java_major_version(jvm_path)
        if java_major is not None and java_major < _REQUIRED_JAVA_MAJOR:
            raise JVMStartError(
                f"Java {_REQUIRED_JAVA_MAJOR} or later is required, "
                f"but Java {java_major} was detected. "
                f"Please install Java {_REQUIRED_JAVA_MAJOR}+ and set JAVA_HOME accordingly."
            )
    except JVMStartError:
        raise
    except Exception:
        pass

    # --- classpath 構築 ---
    jar_path = default_jar_path()
    cp = [str(jar_path)]

    try:
        nested_jars, res_dir = extract_jar_contents(jar_path)
        cp.extend(nested_jars)
        cp.append(res_dir)   # makes getResourceAsStream("/filename.bin") work
    except Exception as e:
        raise JVMStartError(f"Failed to process JAR file: {jar_path}") from e

    if classpath:
        cp.extend(str(Path(p)) for p in classpath)

    # --- JVM オプション構築 ---
    args = _build_jvm_args(java_major, list(jvm_args or []))

    # --- JVM 起動 ---
    try:
        jpype.startJVM(*args, classpath=cp)
    except Exception as e:
        raise JVMStartError(f"Failed to start JVM. classpath={cp}") from e