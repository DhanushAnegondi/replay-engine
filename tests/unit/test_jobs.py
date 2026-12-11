import hashlib
from datetime import date

from replay.jobs import MartJob, QuakeJob, WeatherJob, input_digest


def test_lock_keys_per_dag():
    ds = date(2024, 1, 15)
    assert WeatherJob("raw").lock_keys(ds) == [(1, 20240115)]
    assert QuakeJob("raw").lock_keys(ds) == [(2, 0)]
    assert sorted(MartJob().lock_keys(ds)) == [(1, 20240115), (2, 0), (3, 20240115)]


def test_input_digest_is_the_sha_of_the_sorted_file_shas():
    a, b = "a" * 64, "b" * 64
    expected = hashlib.sha256((a + b).encode()).hexdigest()
    assert input_digest([b, a]) == input_digest([a, b]) == expected
