# DI2 Development Specification (Part 08)

Version: v1.0

# Chapter 12. Screening Plugins

## 12.1 Purpose

Screening plugins prioritize candidate compounds.

## 12.2 Supported Models

-   GraphDTA
-   DrugBAN
-   MolTrans

## 12.3 Standard Input

Protein, ligand library, configuration.

## 12.4 Standard Output

-   ranked_candidates
-   scores
-   metadata
-   artifacts

# Chapter 13. Docking Plugins

## 13.1 Purpose

Docking plugins estimate binding poses and affinity.

## 13.2 Supported Engines

-   AutoDock Vina
-   Gnina

## 13.3 Standard Output

-   docking_score
-   pose_file
-   metadata

# Chapter 14. ADMET Plugins

## 14.1 Purpose

Predict ADMET properties.

## 14.2 Standard Output

-   admet_profile
-   risk_flags
-   summary
-   metadata

All plugins SHALL implement the unified Plugin Interface.

End of Part 08.
