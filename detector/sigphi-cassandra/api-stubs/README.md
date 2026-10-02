# API stubs (not shipped)

Minimal stand-ins for the Cassandra 4.1 classes that `sigphi-cassandra` touches, so the module can be
compile-checked on a machine without Maven Central access (`../build.sh check-cassandra`). They mirror the
signatures in the 4.1 sources; the real build (`mvn package`) compiles against `cassandra-all:4.1.9` and is
the authority. If the real build fails on one of these symbols, the stub is out of date, not the other way round.
