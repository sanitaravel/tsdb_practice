# Docker Compose: compose.yml — Line-by-line tutorial

This document explains each line of the repository's `compose.yml` file so you can understand how the two services (the InfluxDB 3 core and the UI/explorer) are configured and how the configuration maps to runtime behavior.

For reference, here's the original `compose.yml` content:

```yaml
name: influxdb3
services:
  influxdb3-core:
    container_name: influxdb3-core
    image: influxdb:3-core
    ports:
      - 8181:8181
    command:
      - influxdb3
      - serve
      - --node-id=node0
      - --object-store=file
      - --data-dir=/var/lib/influxdb3/data
      - --plugin-dir=/var/lib/influxdb3/plugins
    volumes:
      - ./.influxdb3/core/data:/var/lib/influxdb3/data
      - ./.influxdb3/core/plugins:/var/lib/influxdb3/plugins
    restart: unless-stopped

  influxdb3-explorer:
    image: influxdata/influxdb3-ui:latest
    container_name: influxdb3-explorer
    ports:
      - "8888:8080"
    volumes:
      - ./.influxdb3-ui/db:/db:rw
      - ./.influxdb3-ui/config:/app-root/config:ro
    environment:
      SESSION_SECRET_KEY: "${SESSION_SECRET_KEY:-$(openssl rand -hex 32)}"
    restart: unless-stopped
    command: ["--mode=admin"]
```

Below each original line (numbered) is a short explanation of what it does and any important notes.

1. `name: influxdb3`
   - Sets the Compose project name to `influxdb3`.
   - This name is used as a namespace/prefix by some Docker Compose tooling (for networks, default container names, etc.). If omitted, Compose normally derives the project name from the directory name.

2. `services:`
   - Top-level YAML key that begins the map of services this compose file defines.

3. `influxdb3-core:`
   - The service identifier (a logical name for this service). Compose uses this key to name the service and for dependency references between services.

4. `container_name: influxdb3-core`
   - Forces the container runtime name to `influxdb3-core` instead of the default `project_service_1` style.
   - Useful for simpler container lookups, but be careful if you run multiple instances of the same compose project on the same host (name collisions).

5. `image: influxdb:3-core`
   - The Docker image that will be pulled/used for the service. Here it uses the `influxdb:3-core` image tag.

6. `ports:`
   - Begins a list of port mapping rules from host:container.

7. `- 8181:8181`
   - Maps TCP port `8181` on the host to port `8181` in the container.
   - This exposes the service on the host so you can reach it at `http://localhost:8181` (unless a different host binding is in effect).

8. `command:`
   - Overrides (or supplements) the image's default command/entrypoint. The following lines provide the command as a YAML list (array form).

9. `- influxdb3`
10. `- serve`
11. `- --node-id=node0` - unique node identifier (useful for multi-node setups or distinguishing instances).
12. `- --object-store=file` - tells the server to use a file-backed object store (as opposed to cloud/object stores).
13. `- --data-dir=/var/lib/influxdb3/data` -  file-system locations inside the container where data and plugins will be stored/loaded.
14. `- --plugin-dir=/var/lib/influxdb3/plugins` - file-system locations inside the container where data and plugins will be stored/loaded.
    - These lines together form the final argv that the container runs, equivalent to: `influxdb3 serve --node-id=node0 --object-store=file --data-dir=/var/lib/influxdb3/data --plugin-dir=var/lib/influxdb3/plugins`.
    - Each `-` entry becomes a separate argument; using the list form avoids shell parsing/quoting issues.
15. `volumes:` - Begins a list of volume mounts between the host and container.

16. `- ./.influxdb3/core/data:/var/lib/influxdb3/data` - mounts the host relative path `./.influxdb3/core/data` into the container at `/var/lib/influxdb3/data`. This makes data persistent on the host filesystem so container recreate/restart doesn't lose data.

17. `- ./.influxdb3/core/plugins:/var/lib/influxdb3/plugins` - mounts plugin files/config from the host into the container's plugin directory.

18. `- restart: unless-stopped` - container restart policy: Docker restarts the container on failure, and restarts across daemon restarts, but will not restart if the container was explicitly stopped by the user.

19. `influxdb3-explorer:` a second service — the web UI / explorer for InfluxDB 3.

20. `image: influxdata/influxdb3-ui:latest` - uses the `influxdata/influxdb3-ui:latest` image for the UI.

21. `container_name: influxdb3-explorer` - sets the container name explicitly to `influxdb3-explorer` for convenience.

22. `ports:` - begins the port mapping list for the UI.

23. `- "8888:8080"` - maps host port `8888` to container port `8080` (UI listens on 8080 in the container), you can then browse the UI at `http://localhost:8888`.
24. `volumes:` - begins volume mounts for the UI service.

25. `- ./.influxdb3-ui/db:/db:rw` - mounts local `./.influxdb3-ui/db` into the container at `/db` with explicit read-write mode (`:rw`).

26. `- ./.influxdb3-ui/config:/app-root/config:ro` - mounts local `./.influxdb3-ui/config` into `/app-root/config` inside the container and marks it read-only (`:ro`). Use read-only mounts for config when you don't want the container to modify the host files.
27. `environment:` - begins environment variable definitions for the UI service.

28. `SESSION_SECRET_KEY: "${SESSION_SECRET_KEY:-$(openssl rand -hex 32)}"`

    - Attempts to set the `SESSION_SECRET_KEY` environment variable.
    - The syntax `${SESSION_SECRET_KEY:-default}` is a Compose variable substitution: if `SESSION_SECRET_KEY` is set in the environment, it will be used; otherwise the literal `default` is used.
    - Important note: Compose variable substitution does not execute shell commands inside the default value. The `$(openssl rand -hex 32)` part will not be executed by Docker Compose; it will be treated as a literal string unless you pre-generate and export a value for `SESSION_SECRET_KEY` in your shell or `.env` file.
    - Recommended approaches:
      - Generate and export the key before starting compose (Linux/macOS example):

       ```bash
       export SESSION_SECRET_KEY=$(openssl rand -hex 32)
       docker compose up -d
       ```

      - Or create a `.env` file next to `compose.yml` with a pre-generated `SESSION_SECRET_KEY=<hex>` line.

29. `restart: unless-stopped` - same restart policy as the core service.

30. `command: ["--mode=admin"]` - overrides the container command/arguments and passes `--mode=admin` to the UI's entrypoint. This YAML list form is equivalent to `command: --mode=admin` but avoids shell parsing.

---

Quick run notes

- To start both services in the background (recommended):

```bash
docker compose up -d
```

- To stop and remove containers created by Compose:

```bash
docker compose down
```

- If you rely on the `SESSION_SECRET_KEY` default shown in the file, pre-generate and export it or put it in a `.env` file — otherwise the default will literally be `$(openssl rand -hex 32)` which is not secure and not executed by Compose.
