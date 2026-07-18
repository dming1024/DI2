# DI2 Development Specification (Part 05)

Version: v1.0

# Chapter 7. Plugin Interface

## 7.1 Interface Contract

Every plugin SHALL implement a unified interface.

## 7.2 Required Methods

-   initialize(config)
-   validate(input)
-   run(input)
-   postprocess(result)
-   cleanup()

## 7.3 Input Object

PluginInput: - job_id - target_id - input_files - parameters - metadata

## 7.4 Output Object

PluginResult: - status - outputs - metrics - logs - metadata

## 7.5 Error Handling

Plugins SHALL raise standardized exceptions only.

## 7.6 Logging

Plugins SHALL emit structured logs through the framework logger.

## 7.7 Versioning

Each plugin SHALL define: - plugin_id - version - api_version

End of Part 05.
