# PLE Docker checks

The [submitted commit](https://github.com/Suryanshu01/datum-ple/tree/30d4262d37a76a2b1478fb10e3018a4ee4bbc669) and [custom prototype](https://github.com/Suryanshu01/datum-ple/tree/962b4d29f745ba5390bdcb20ef9a61bab00c8520) have separate pinned checkouts. This branch only tests them. The reference study lives on [study](https://github.com/Suryanshu01/datum-ple/tree/study).

Run with Git, uv, Python 3.10+ and a local Linux Docker daemon. On Windows, use the WSL terminal that can access Docker Desktop. The script fetches the public commits in a temporary directory and tests one image at a time. The default command validates the submitted YAML and artifacts, calls the official builder, starts the server in a network-isolated container, checks two WebSocket handshakes and pings, and asks the installed Pi executable for its version. No credentials or gated data are needed.

```bash
python3 docker_check.py
python3 docker_check.py --prototype
```

Use `--static` for just the specification and artifact checks or the prototype's unit tests. A successful Docker check here establishes that the bundle builds and listens. Model connectivity, a real task, tool use and scoring remain separate. To run the official kit check on the submitted Pi commit on a machine with a [configured model proxy](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/docs/models.md), use `python3 docker_check.py --live`. This optional mode can incur inference charges and is disabled on GitHub Actions. Keep credentials in the local environment, outside the repository. The full development benchmark also needs access to the gated task data.
