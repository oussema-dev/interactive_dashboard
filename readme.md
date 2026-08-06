# A data-driven interactive dashboard that detects early signs of illness and fatigue in athletes using multi-signal risk scoring and rolling baseline analysis

This interactive dashboard transforms physiological and subjective athlete data into actionable insights for coaches and performance staff. It helps:

- Detect early warning signs of illness or overtraining
- Monitor deviations from an athlete’s normal baseline
- Combine multiple metrics into a single risk score
- Identify which signals are driving risk

## Dashboard Capabilities

- **Athlete/Config Selection**  
  Select the athlete and and the desired config to be applied.

- **Date Range Selection**  
  Select the date range of interest to plot.

- **Custom Signal Selection**  
  Choose physiological and subjective metrics for analysis.

- **Adaptive Risk Scoring**  
  Computes daily risk score based on normalized deviations from rolling baseline.

- **Signal Weighting**  
  Adjust the influence of each signal (0–100) on the risk score.

- **Signal Deviation Direction**  
  Assign physiological meaning to selected signals by selecting the direction by which they influence the risk score.

- **Dynamic Risk Threshold**  
  Define what constitutes a “high risk” day.

- **Interactive Visualization**  
  - Smoothed signal deviation curves  
  - Daily risk score trend  
  - High-risk day markers  
  - Training/race day markers  

- **Real-Time Updates**  
  All changes instantly update the dashboard.

- **Configuration Saving & History**  
  Stores all saved configurations in a JSON file and automatically restores last saved setup per athlete.

## Screenshots

### Dashboard Overview
![Dashboard Overview](images/dashboard.png)  
*Main interface showing athlete selection, signal controls, and risk visualization. Red markers indicate high-risk days. Blue triangles mark training/race days interrupted due to illness. Orange markers indicate days with reported illness symptoms*

## Create conda environment

cd to the root folder and run the following commands:
- `conda create --name dashboard python=3.12.4 -y`
- `conda activate dashboard`
- `pip install -r requirements.txt`

## Run the dashboard

Activate the environment and run the following command:
- `python dashboard.py`
- go to the url `http://127.0.0.1:8050/` on your browser
**Note: the dataset (merged_data.csv) and athlete parameters associated with this project are not provided for privacy reasons, only the codebase is available**