"""SMEGROW scheduled-AI package.

Import concrete submodules directly (``service`` / ``scheduler``). Keeping this
package initializer lightweight avoids database/scheduler side effects during
static tooling and unit-test discovery.
"""

__all__: list[str] = []
