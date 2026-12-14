from importlib.metadata import PackageNotFoundError, version


def package_version() -> str:
    try:
        return version('nlp4j-local-search')
    except PackageNotFoundError:
        return '0.10.0'
