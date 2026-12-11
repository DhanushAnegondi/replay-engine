create role airflow login password 'airflow';
create database airflow owner airflow;

create role warehouse login password 'warehouse';
create database warehouse owner warehouse;
