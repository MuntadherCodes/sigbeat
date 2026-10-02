package org.apache.cassandra.io;
public interface IVersionedSerializer<T> { long serializedSize(T t, int version); }
