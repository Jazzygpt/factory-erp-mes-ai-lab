# Demo videos

All videos have captions and no sound.

| Video | Length | What it shows |
| --- | ---: | --- |
| **[Full project](full-project.mp4)** | 2:43 | From machine signal to human decision, across every part of the lab |
| [ERP and MES investigation](erp-mes-investigation.mp4) | 0:57 | Why the ERP and MES disagree on `MFG-WO-2026-00003` |
| [Machine data](opcua-machine-data.mp4) | 1:14 | OPC UA to MES, with an outage, a restart and a duplicate |
| [Camera check](vision-inspection.mp4) | 0:55 | YOLO11 result stored and confirmed by the MES |
| [Lidar stock check](lidar-stock-check.mp4) | 1:25 | Rack scan compared with ERP stock |
| [Robot rescan](robot-rescan.mp4) | 1:24 | A person approves, a simulated robot checks the slot |
| [AI stock investigation](ai-stock-investigation.mp4) | 0:51 | Claude suggests a cause, fixed rules can refuse it |
| [Help desk](../../helpdesk/docs/demo.mp4) | 1:29 | The operator web app |

## How they were recorded

- **ERP and MES investigation, AI stock investigation:** results read from the running lab on 26 December 2026 and laid out for the video. The accepted AI suggestion is from 25 December.
- **Machine data, camera, lidar, robot:** this repository's code, run on 26 December 2026 in a separate test environment with real PostgreSQL, Mosquitto and Node-RED. A stand-in with the same stock figures replaced ERPNext. A script clicked the approval page as "Demo user".
- **Camera check:** two test photos were used in place of the phone camera. Camera to MES on the laptop is still to be confirmed.
- **Robot film:** the drives to R2C1 and R2C4 were filmed in separate runs of the same check, and play at 2x speed.

Machines, production quantities, the rack, the lidar and the robot are simulated.

Test photos: `coffee` and `brick` from the scikit-image sample data. Built with AI coding assistance.
