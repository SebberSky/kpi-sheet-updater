pipeline {
  agent any
  parameters {
    string(name: 'MONTH', defaultValue: 'auto', description: 'YYYY-MM or auto')
    booleanParam(name: 'DRY_RUN', defaultValue: false, description: 'Print metrics without writing the sheet')
  }
  triggers {
    cron('0 9 2 * *')
  }
  options {
    timestamps()
    disableConcurrentBuilds()
  }
  stages {
    stage('Update KPI sheet') {
      steps {
        withCredentials([
          string(credentialsId: 'nr-user-api-key', variable: 'NEW_RELIC_USER_API_KEY'),
          string(credentialsId: 'kpi-google-sa-json', variable: 'GOOGLE_SA_JSON')
        ]) {
          sh '''
            set -eu
            python3 -m venv .venv
            .venv/bin/pip install -r requirements.txt
            umask 077
            printf '%s' "$GOOGLE_SA_JSON" > "$WORKSPACE/kpi-google-sa.json"
            export GOOGLE_APPLICATION_CREDENTIALS="$WORKSPACE/kpi-google-sa.json"
            extra=""
            if [ "${DRY_RUN:-false}" = "true" ]; then
              extra="--dry-run"
            fi
            .venv/bin/python cli.py --month "${MONTH:-auto}" ${extra}
          '''
        }
      }
    }
  }
  post {
    always {
      sh 'rm -f "$WORKSPACE/kpi-google-sa.json"'
    }
    failure {
      echo 'KPI-Sheet-Monthly failed'
    }
  }
}
