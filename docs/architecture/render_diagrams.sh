#!/usr/bin/env bash
# =============================================================================
# Render the PlantUML diagram sources in this directory to PNG files.
#
# Usage:
#   PLANTUML_JAR=/path/to/plantuml.jar ./render_diagrams.sh
#
# The script needs Java and a PlantUML jar (tested with PlantUML 1.2026.10).
# Graphviz (dot) is used by PlantUML for the component and activity diagrams.
# =============================================================================
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
PLANTUML_JAR="${PLANTUML_JAR:-plantuml.jar}"

if [[ ! -f "$PLANTUML_JAR" ]]; then
  echo "PlantUML jar not found: $PLANTUML_JAR" >&2
  echo "Set PLANTUML_JAR to the path of plantuml.jar and try again." >&2
  exit 1
fi

java -jar "$PLANTUML_JAR" -tpng -charset UTF-8 ./*.puml
echo "Rendered PNG diagrams from PlantUML sources."
