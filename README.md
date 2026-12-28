
# AI Cheating Detection System

## Overview

The AI Cheating Detection System is a real-time examination monitoring application developed using Python, Artificial Intelligence and Computer Vision.

The main objective of this project is to assist examiners in identifying activities such as head movements, eye movements, mobile phone usage, missing faces and the presence of multiple people during examinations.

The application provides real-time warnings, maintains examination records and automatically generates detailed reports for human review.

## Key Features

- Real-time webcam monitoring.
- Head movement detection.
- Eye movement detection.
- Mobile phone detection using YOLOv8.
- Missing face detection.
- Multiple face detection.
- Five-second initial calibration.
- One-second warning threshold.
- Automatic audio alerts.
- Background AI processing using multithreading.
- Real-time FPS monitoring.
- Interactive desktop dashboard.
- SQLite database integration.
- Examination history management.
- Automatic CSV report generation.
- Automatic PDF report generation.
- Manual PDF generation and viewing.

## Technologies Used

| Technology | Purpose |
|------------|---------|
| Python 3.11 | Application development |
| OpenCV | Real-time video processing |
| MediaPipe | Facial and eye landmark detection |
| YOLOv8 | Mobile phone detection |
| NumPy | Numerical calculations |
| CustomTkinter | Graphical user interface |
| Pillow | Image processing and display |
| SQLite | Database management |
| ReportLab | PDF report generation |
| Multithreading | Background processing |

## Project Structure

    Cheating_Detector/
    |-- gui.py
    |-- main.py
    |-- eye_detector.py
    |-- phone_detector.py
    |-- database.py
    |-- pdf_report.py
    |-- requirements.txt
    |-- README.md
    |-- .gitignore

## Installation and Setup

### 1. Clone the repository

    git clone https://github.com/YOUR_USERNAME/AI-Cheating-Detection-System.git

### 2. Navigate to the project directory

    cd AI-Cheating-Detection-System

### 3. Create a virtual environment

    py -3.11 -m venv venv

### 4. Install the required libraries

    .\venv\Scripts\python.exe -m pip install -r requirements.txt

### 5. Download the YOLOv8 model

    .\venv\Scripts\python.exe -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

### 6. Initialize the database

    .\venv\Scripts\python.exe database.py

### 7. Run the application

    .\venv\Scripts\python.exe gui.py

## How the System Works

The examiner enters the student's name, registration number and examination name before starting the examination.

The student completes a five-second calibration process by looking naturally at the centre of the screen.

OpenCV captures real-time webcam frames, while MediaPipe processes facial landmarks to estimate head and eye movements.

YOLOv8 runs in a background thread to detect mobile phones without unnecessarily blocking webcam processing.

When a monitored activity continues for at least one second, the system generates an audio warning and records the event.

The examination details and warning history are stored in an SQLite database. When the examination ends, the application automatically generates a PDF report.

Examiners can access previous examination sessions, review warnings and view generated reports through the examination history dashboard.

## System Architecture

    Live Webcam
         |
    OpenCV Video Processing
         |
    MediaPipe and YOLOv8
         |
    Head, Eye, Face and Phone Detection
         |
    Warning Management System
         |
    CustomTkinter Dashboard
         |
    SQLite Database and CSV Storage
         |
    Automatic PDF Report Generation

## Database Management

The application uses SQLite to manage examination records locally.

The database contains two main tables:

### exam_sessions

Stores student information, registration numbers, examination names, start and end times, examination duration, session status and total warnings.

### warnings

Stores individual warning events, timestamps, duration at the time of the alert and associated examination session IDs.

## Report Generation

The application generates CSV and PDF reports for examination review.

The PDF report contains:

- Student name and registration number.
- Examination name and session ID.
- Examination start and end times.
- Total examination duration.
- Category-wise warning statistics.
- Total number of warnings.
- Detailed warning history.
- Examination completion status.
- Examiner review and signature section.

All reports are stored locally inside the reports folder.

## System Requirements

- Windows 10 or Windows 11.
- Python 3.11.
- Working webcam.
- Internet connection for the initial YOLOv8 model download.
- Sufficient memory and processing power for real-time monitoring.

## Challenges and Learning Experience

During the development of this project, I explored several technical challenges, including real-time video processing, facial landmark tracking, object detection and combining multiple AI models within a single application.

I implemented background processing using multithreading to reduce delays caused by object detection and maintain a responsive graphical interface.

I also integrated database management and automated report generation to make the application more practical and user-friendly.

This project helped me develop practical knowledge of artificial intelligence, computer vision, Python programming, software development and database management.

## Limitations

The performance of the application depends on lighting conditions, camera quality, calibration and hardware capabilities.

Head and eye movement detection provides approximate results and may occasionally generate incorrect warnings.

Automated warnings should not be considered direct evidence of cheating. The application is intended to assist examiners, and final decisions require human review.

Student information and examination records must be handled securely and protected against unauthorized access.

## Future Enhancements

- Secure administrator authentication.
- Role-based access control.
- Encrypted database storage.
- Improved detection accuracy.
- Advanced head pose estimation.
- Web-based examination monitoring dashboard.
- Multiple student monitoring.
- Cloud database integration.
- Advanced examination analytics.
- Improved application security.
- Cross-platform support.

## Project Objective

The objective of this project is to explore how Artificial Intelligence and Computer Vision can support examination monitoring and reduce the manual effort required to review selected activities.

This project also provides an opportunity to apply theoretical computer science concepts to a practical software application.

## Author

### Yaramala Kiran Kumar Reddy

**MSc Advanced Computer Science (Currently Pursuing)**

University of Hertfordshire, United Kingdom

**Bachelor of Technology in Computer Science and Engineering**

Kalasalingam Academy of Research and Education, India

### About Me

I am currently pursuing my MSc in Advanced Computer Science at the University of Hertfordshire, United Kingdom.

I am passionate about Artificial Intelligence, Machine Learning, Computer Vision, Data Science and Software Development.

I enjoy developing practical applications that solve real-world problems while continuously improving my technical knowledge, programming skills and problem-solving abilities.

This project reflects my interest in developing intelligent software applications using modern computer science technologies.

## Conclusion

The AI Cheating Detection System combines artificial intelligence, computer vision, object detection, database management and automated report generation within a single desktop application.

The project demonstrates the practical application of computer science technologies in education and provides a foundation for developing more advanced examination monitoring systems.

## Acknowledgements

This project was developed for educational and learning purposes using Python and open-source computer vision libraries.


## Application Screenshots

### Main Dashboard
![Dashboard](screenshots/dashboard.png)

### Real-Time AI Monitoring
![Live Monitoring](screenshots/live_monitoring.png)

### Mobile Phone Detection
![Phone Detection](screenshots/phone_detection.png)

### Examination History
![Exam History](screenshots/exam_history.png)


## System Architecture

```mermaid
flowchart TD
    A[Live Webcam] --> B[OpenCV Frame Processing]
    B --> C[MediaPipe Face Mesh]
    B --> D[YOLOv8 Phone Detection]

    C --> E[Head Movement Detection]
    C --> F[Eye Movement Detection]
    C --> G[Missing and Multiple Face Detection]

    E --> H[Warning Engine]
    F --> H
    G --> H
    D --> H

    H --> I[One Second Warning Threshold]
    I --> J[Audio Alarm]
    I --> K[CustomTkinter Dashboard]
    I --> L[SQLite Database]
    I --> M[CSV Warning Logs]

    L --> N[ReportLab PDF Generation]
    N --> O[Examination Report]
    O --> P[Human Review]
```
## Project Demonstration

Watch the live demonstration of the AI Cheating Detection
System, including real-time monitoring, automated warnings,
mobile phone detection and report generation.

[![Watch Project Demo](https://img.youtube.com/vi/Z7uC5qZgJxk/0.jpg)](https://youtu.be/Z7uC5qZgJxk)

[Watch Full Demonstration on YouTube](https://youtu.be/Z7uC5qZgJxk)