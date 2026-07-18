# DI2 Development Specification (Part 09)

Version: v1.0

# Chapter 15. Ranking Module

## 15.1 Purpose

Aggregate outputs from screening, docking and ADMET into a unified
ranking.

## 15.2 Inputs

-   ScreeningResult
-   DockingResult
-   ADMETResult

## 15.3 Outputs

-   ranked_candidates
-   composite_scores
-   ranking_metadata

## 15.4 Ranking Strategy

The ranking strategy SHALL be configurable.

# Chapter 16. Report Module

## 16.1 Purpose

Generate standardized workflow reports.

## 16.2 Supported Formats

-   HTML
-   PDF
-   JSON

## 16.3 Report Sections

-   Workflow Summary
-   Assessment
-   Screening
-   Docking
-   ADMET
-   Ranking
-   Runtime Metadata

# Chapter 17. REST API

## 17.1 Core Endpoints

POST /workflows GET /workflows/{id} GET /results/{id} GET /reports/{id}

## 17.2 Response Format

All API responses SHALL use a standardized JSON schema.

End of Part 09.
