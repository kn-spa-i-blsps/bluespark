# BlueSpark

BlueSpark is an AUV (autonomous underwater vehicle) project designed for a wide variety of technical tasks, from seafloor mapping and underwater infrastructure inspection, through environmental data collection, to rare metal prospecting, ultimately intended for multi-robot operation.

This repository contains the code responsible for the robot's control and missions. For more information about the entire project, not just the code, check out the [project website](https://knspaiblsps.pl/project.html?id=bluespark).

Codebase and information about research and development of BlueSpark's *computer vision* can be found [here](https://github.com/MaciejBorowiecki/BlueSpark-autonomy).

# Prerequisites
The recommended and easiest way to run the BlueSpark codebase is using Docker. This ensures a consistent environment and eliminates the need for complex local setup.

## Host Requirements
Docker installed on your machine.

## Environment Stack
The Docker image is pre-configured with the following stack. If you choose to build the project locally without Docker, ensure you have these dependencies installed:

- **Framework**: ROS 2 Jazzy
- **Build System**: colcon (python3-colcon-common-extensions)
- **Python**: Python 3 and pip
- **System Libraries**: libgl1-mesa-glx (required for OpenGL/graphical interfaces)
- **Python Packages**: Specific Python dependencies are listed in the `requirements.txt` file.

# Running on the Raspberry Pis

## Where the Docker image comes from
The Pis do not build the Docker image themselves. On a Pi a build is slow, and it writes gigabytes to the SD card, which wears the card out. GitHub builds the image instead:

1. A change to `Dockerfile` or `requirements.txt` is merged into `main`.
2. GitHub Actions ([`.github/workflows/docker-image.yml`](.github/workflows/docker-image.yml)) builds the image on an ARM computer, the same processor type as the Pis.
3. It publishes the image to the organisation's Packages as `ghcr.io/kn-spa-i-blsps/bluespark`, with two tags: `latest` (the newest) and the hash of the commit that built it.
4. The Pis download it: `docker-compose.prod.yml` and `docker-compose.bench.yml` use this image.

Your code is not in the image. It is mounted into the container from the repo folder. A code change still only needs `git pull` and a restart. A new image is needed only when the environment changes (system packages, Python libraries).

Pull requests that change the `Dockerfile` also build the image and publish it as a test image, `pr-<number>`. A recipe that does not build on ARM shows up as a failed check before the merge, and the test image can be tried on a Pi before the merge (see below). A test image never replaces `latest`.

On a laptop, keep using `docker-compose.dev.yml`. It builds the image locally, because the published image only runs on ARM and laptops have x86 processors.

## Updating and starting a Pi
In the repo folder on the Pi:

```bash
./start_docker.sh
```

The script downloads the newest image if there is internet, starts this Pi's role (`WHICH_RPI` in `.env`) in the background and shows the logs. Ctrl+C closes only the log view.

To do this at every boot, so that no one has to remember it, install the systemd unit from [`deploy/bluespark.service`](deploy/bluespark.service). The steps are in the file's header. With internet the Pi updates itself when it boots. Without internet it starts with the image it already has.

## No internet (e.g. at the pool or a competition)
A Pi without internet keeps using the image it already has, so the robot still starts. To give a Pi a new image (or its first one) without internet, download the image on a laptop while it has internet, then send it to the Pi over the network cable:

```bash
docker pull --platform linux/arm64 ghcr.io/kn-spa-i-blsps/bluespark:latest
docker save ghcr.io/kn-spa-i-blsps/bluespark:latest | ssh <user>@<pi-address> docker load
```

## Using a specific image (going back, testing a pull request)
By default a Pi uses `latest`. To use another image instead, add a line to `.env` on the Pi:

```bash
IMAGE_TAG=<full commit hash>   # going back: the image of an older commit (Packages tab on GitHub)
IMAGE_TAG=pr-<number>          # testing: the image of a pull request, before it is merged
```

Then run `./start_docker.sh`. To go back to the newest image, remove that line and run the script again.

When testing a pull request, also check out its branch on the Pi (`git switch <branch>`), so the compose files and scripts match the image.

## Why GitHub Container Registry
- It lives next to the code, in the same organisation. There is no extra account or service to set up.
- The workflow logs in with the temporary token GitHub gives every run, so no password has to be stored anywhere.
- Public images can be downloaded without logging in, so the Pis need no credentials.
- Docker Hub would need a separate account, and it limits downloads by anonymous users.

# Packages 

## bluespark_vision

This package contains the core **vision node** and supporting perception modules responsible for real-time **object detection**, **distance, and angle estimation**. The main vision_node processes camera frames and publishes the 3D position, camera angles, and rotation of detected targets. It utilizes a YOLO-based object detector, a universal camera interface (supporting both USB and Raspberry Pi CSI cameras), and a distance calculator for mathematical pose estimation.

## bluespark_interfaces

This package contains custom ROS 2 interfaces, currently supporting features such as:

#### Custom messages
- `DetectedObject` - specific information about detected objects.
    - `DetectedObjectArray` - an array of `DetectedObject` messages, published together in a single message for efficiency and convenience.


## bluespark_control

In this package there are nodes rosposible for low level control over mission of the BlueSpark robot. Their main tasks are: arming (or disarming), status checking (connected or disconnected) and mode setting. To do so they mostly use services launched by mavros, so before using any node from those: **SetModeNode**, **StateListener**,
**ArmingNode** make sure that the mavros is launched.

Furthermore, in this package there is also **RCOverrideNode**, responsible for sending RC Override channels to the engines. In fact, the node simulates the RC controler in hand of a pilot. It lanuches services of all available degrees of freedom for other nodes to call.

#### Custom services
- `SetRCOverride` - setting override using OverrideRCIn mavros service.