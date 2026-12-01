# Project
Design coordination issues as leading indicators of planning reliability: evidence from open building information modelling data

# Explanation
A study to examine whether design coordination issues recorded during building information modelling (BIM) coordination are associated with the reliability of construction production planning.

# Script order
script 01_bcf - Transforms the 20 .bcfzip files in Checks/BCF into a chart with one issue per line. Creates issues.csv, issues_raw.csv, component_guids_overflow.csv. The files are created in Checks/BCF and might need to be moved.

script 02_ifc_schedule - Reads "As Planned models" and generates schedule_versions.csv, which helps compare the given schedules. The file is created in "As Planned models" and might need to be moved.

script 03_eventlog - Reads "Schependomlaan eventlog as planned data incl as built data.csv" and generates tasks_adherence.csv, which helps determine tasks that were finished on time. The file is created in "Event log/Eventlog with As Built information" and might need to be moved.

script 04_guid_check - Reads "issues.csv" and "Schependomlaan eventlog as planned data incl as built data.csv" and prints the number of unique GUIDs in "issues.csv", the amount shared between the two files and the percentage of GUIDs from "issues.csv" found in "Schependomlaan eventlog as planned data incl as built data.csv", respectively. The paths might need to be changed.

script 05_crosswalk - Reads "Schependomlaan eventlog as planned data incl as built data.csv" and creates "crosswalk.csv" in the same file.

script 06_variables - Reads "Schependomlaan eventlog as planned data incl as built data.csv", "crosswalk.csv" and "issues_coded.csv" and creates "analysis_tasks.csv" and "analysis_trades.csv".

script 07_testes_v2 - Reads "analysis_tasks_1.csv", "analysis_tasks.csv", "crosswalk_1.csv" and "issues_coded.csv" and creates charts 5, 6 and 7 of the paper as .csv files in a file named "outputs".

# Requirements
pandas, numpy, scipy, ifcopenshell