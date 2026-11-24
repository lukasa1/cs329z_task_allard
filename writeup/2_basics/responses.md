# Section 2: Basics

## 2.2.1 Docker ensures reproducibility

**Problem 1 (`docker-setup`)**

1. Paste the commands you used to pull `ubuntu:22.04` and start an interactive container, followed by the output from inside the container that confirms its operating system (e.g., `cat /etc/os-release`).

   ```text
   $ docker pull ubuntu:22.04
   22.04: Pulling from library/ubuntu
   f74d428f3a50: Pulling fs layer
   f74d428f3a50: Download complete
   f74d428f3a50: Pull complete
   Digest: sha256:f64b2ffc2f10ab8f8505aa56b2664bd846cbb9df87c7e2532e30f7667021c0e6
   Status: Downloaded newer image for ubuntu:22.04
   docker.io/library/ubuntu:22.04

   $ docker images ubuntu:22.04
   REPOSITORY   TAG       IMAGE ID       CREATED      SIZE
   ubuntu       22.04     f64b2ffc2f10   6 days ago   108MB

   # Start an interactive container (-i keeps stdin open, --rm deletes the
   # container on exit). The four commands below were typed into the
   # container's bash shell over stdin.
   $ docker run -i --rm ubuntu:22.04 bash
   cat /etc/os-release
   PRETTY_NAME="Ubuntu 22.04.5 LTS"
   NAME="Ubuntu"
   VERSION_ID="22.04"
   VERSION="22.04.5 LTS (Jammy Jellyfish)"
   VERSION_CODENAME=jammy
   ID=ubuntu
   ID_LIKE=debian
   HOME_URL="https://www.ubuntu.com/"
   SUPPORT_URL="https://help.ubuntu.com/"
   BUG_REPORT_URL="https://bugs.launchpad.net/ubuntu/"
   PRIVACY_POLICY_URL="https://www.ubuntu.com/legal/terms-and-policies/privacy-policy"
   UBUNTU_CODENAME=jammy
   uname -srm
   Linux 6.10.14-linuxkit aarch64
   whoami
   root
   hostname
   2d95e236ec40
   exit

   # Back on the host (a MacBook), for comparison:
   $ uname -srm
   Darwin 25.5.0 arm64
   ```

   The container reports Ubuntu 22.04.5 LTS on a Linux kernel, while the host is macOS (Darwin), which confirms the commands ran inside the container's own operating system and not on the Mac.

## 2.2.2 Harbor defines evaluation primitives

**Problem 2 (`harbor-setup`)**

1. Paste the output of `uv run harbor --version` and `docker version`.

   ```text
   $ uv run harbor --version
   0.18.0

   $ docker version
   Client:
    Version:           28.3.2
    API version:       1.51
    Go version:        go1.24.5
    Git commit:        578ccf6
    Built:             Wed Jul  9 16:12:57 2025
    OS/Arch:           darwin/arm64
    Context:           desktop-linux

   Server: Docker Desktop 4.43.2 (199162)
    Engine:
     Version:          28.3.2
     API version:      1.51 (minimum version 1.24)
     Go version:       go1.24.5
     Git commit:       e77ff99
     Built:            Wed Jul  9 16:13:56 2025
     OS/Arch:          linux/arm64
     Experimental:     false
    containerd:
     Version:          1.7.27
     GitCommit:        05044ec0a9a75232cad458027ca83437aae3f4da
    runc:
     Version:          1.2.5
     GitCommit:        v1.2.5-0-g59923ef
    docker-init:
     Version:          0.19.0
     GitCommit:        de40ad0
   ```

   `harbor --version` runs and reports 0.18.0. `docker version` prints a `Server` section (Docker Desktop 4.43.2, engine 28.3.2) in addition to the `Client` section, which confirms the Docker client can reach the Docker server; if the server were unreachable, that section would be replaced by a connection error.

2. From `uv run harbor --help`, which commands start an evaluation job and browse completed results?

   `harbor run` starts an evaluation job; the help text lists it as "Start a job. Alias for `harbor job start`." `harbor view` browses completed results; it is listed as "Start web server to browse trajectory files," and is pointed at a jobs directory (for example `uv run harbor view writeup/3_run_example_tasks/artifacts`).
