package org.apache.cassandra.gms;
import org.apache.cassandra.locator.InetAddressAndPort;
public interface IFailureDetectionEventListener { void convict(InetAddressAndPort ep, double phi); }
