FROM apache/airflow:3.4.1-python3.12

ARG PG_JDBC_VERSION=42.7.15
ARG PG_JDBC_SHA256=9776fca62dfc84f312d5c1aff9791f6f3cf56d518a8eca4a3a8dca7a95ef8881

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends openjdk-21-jre-headless \
 && apt-get clean \
 && mkdir -p /opt/spark-jars \
 && curl -fsSL -o /opt/spark-jars/postgresql.jar \
      "https://repo1.maven.org/maven2/org/postgresql/postgresql/${PG_JDBC_VERSION}/postgresql-${PG_JDBC_VERSION}.jar" \
 && echo "${PG_JDBC_SHA256}  /opt/spark-jars/postgresql.jar" | sha256sum -c -

USER airflow
RUN pip install --no-cache-dir pyspark==4.3.0 pytest
