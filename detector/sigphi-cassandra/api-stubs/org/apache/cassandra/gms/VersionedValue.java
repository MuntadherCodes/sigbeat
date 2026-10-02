package org.apache.cassandra.gms;
public class VersionedValue {
    public final int version; public final String value;
    private VersionedValue(String value, int version) { this.value = value; this.version = version; }
    public static VersionedValue unsafeMakeVersionedValue(String value, int version) { return new VersionedValue(value, version); }
}
