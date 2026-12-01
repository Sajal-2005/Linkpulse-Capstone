pipeline {
  agent any

  options {
    timestamps()
    buildDiscarder(logRotator(numToKeepStr: '20', artifactNumToKeepStr: '10'))
    timeout(time: 30, unit: 'MINUTES')
    disableConcurrentBuilds()
  }

  parameters {
    string(name: 'DOCKERHUB_USER', defaultValue: 'linkpulse', description: 'Docker Hub namespace')
    string(name: 'GITOPS_BRANCH', defaultValue: 'main', description: 'Branch Argo CD watches')
  }

  environment {
    APP_NAME         = 'linkpulse'
    TEST_COMPOSE     = 'docker-compose.test.yml'
    DOCKERHUB_CRED   = 'dockerhub-credentials'
    GITOPS_CRED      = 'github-credentials'
    DOCKER_BUILDKIT  = '1'
    IMAGE            = "docker.io/${params.DOCKERHUB_USER}/linkpulse"
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script {
          env.SHORT_SHA = sh(returnStdout: true, script: 'git rev-parse --short=7 HEAD').trim()
          env.BUILD_DATE = sh(returnStdout: true, script: "date -u +%Y-%m-%dT%H:%M:%SZ").trim()
          echo "Building ${env.APP_NAME} at ${env.SHORT_SHA} (${env.BUILD_DATE})"
        }
      }
    }

    stage('Test') {
      steps {
        sh 'mkdir -p reports logs'
        sh "docker compose -f ${TEST_COMPOSE} up --build --abort-on-container-exit --exit-code-from test"
      }
      post {
        always {
          junit allowEmptyResults: true, testResults: 'reports/pytest.xml'
          sh "docker compose -f ${TEST_COMPOSE} down -v --remove-orphans || true"
        }
      }
    }

    stage('Static analysis') {
      steps {
        sh "docker compose -f ${TEST_COMPOSE} run --rm --no-deps test python -m bandit -q -r app -ll -ii"
        sh "docker compose -f ${TEST_COMPOSE} run --rm --no-deps test python -m ruff check app tests"
        sh "docker compose -f ${TEST_COMPOSE} down -v --remove-orphans || true"
      }
    }

    stage('Build image') {
      steps {
        sh """
          docker build \
            --target runtime \
            --build-arg APP_VERSION=1.0.0 \
            --build-arg GIT_SHA=${env.SHORT_SHA} \
            --build-arg BUILD_DATE=${env.BUILD_DATE} \
            -t ${IMAGE}:${env.SHORT_SHA} \
            -t ${IMAGE}:latest .
        """
        sh "docker image inspect ${IMAGE}:${env.SHORT_SHA} --format '{{.Id}} {{.Size}}'"
      }
    }

    stage('Image scan') {
      steps {
        sh "mkdir -p reports"
        sh "trivy image --quiet --format table --output reports/trivy.txt ${IMAGE}:${env.SHORT_SHA} || true"
        sh """
          trivy image --quiet --severity CRITICAL --ignore-unfixed \
            --exit-code 1 ${IMAGE}:${env.SHORT_SHA}
        """
        archiveArtifacts artifacts: 'reports/trivy.txt', allowEmptyArchive: true
      }
    }

    stage('Publish') {
      when { branch 'main' }
      steps {
        withCredentials([usernamePassword(credentialsId: env.DOCKERHUB_CRED,
                                          usernameVariable: 'DOCKER_USER',
                                          passwordVariable: 'DOCKER_PASS')]) {
          sh 'echo "$DOCKER_PASS" | docker login -u "$DOCKER_USER" --password-stdin'
          sh "docker push ${IMAGE}:${env.SHORT_SHA}"
          sh "docker push ${IMAGE}:latest"
        }
      }
    }

    stage('GitOps manifest update') {
      when { branch 'main' }
      steps {
        withCredentials([usernamePassword(credentialsId: env.GITOPS_CRED,
                                          usernameVariable: 'GIT_USER',
                                          passwordVariable: 'GIT_TOKEN')]) {
          sh """
            python3 scripts/update_image.py \
              --file k8s/deployment-blue.yaml \
              --image '${IMAGE}:${env.SHORT_SHA}'
            if git diff --quiet -- k8s/deployment-blue.yaml; then
              echo 'Manifest already current; nothing to commit.'
              exit 0
            fi
            git config user.name 'linkpulse-ci'
            git config user.email 'ci@linkpulse.local'
            git add k8s/deployment-blue.yaml
            git commit -m "gitops: ${env.SHORT_SHA} -> ${IMAGE}:${env.SHORT_SHA} [skip ci]"
            git push origin HEAD:${params.GITOPS_BRANCH}
          """
        }
      }
    }

    stage('Argo CD verification') {
      when { branch 'main' }
      steps {
        sh 'kubectl --namespace argocd get application linkpulse -o jsonpath="{.status.sync.status} {.status.health.status}" || true'
      }
    }
  }

  post {
    success {
      echo "LinkPulse ${env.SHORT_SHA} passed all stages."
    }
    failure {
      echo "Pipeline failed for ${env.SHORT_SHA}; see the archived trivy report and test results."
    }
    always {
      cleanWs()
    }
  }
}
