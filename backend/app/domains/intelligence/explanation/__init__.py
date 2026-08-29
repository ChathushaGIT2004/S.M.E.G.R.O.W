"""Read-only SMEGROW AI explanation package.

Import concrete submodules directly. Keeping package import side-effect free avoids
loading database/application services when only schemas or providers are needed.
"""

__all__: list[str] = []
