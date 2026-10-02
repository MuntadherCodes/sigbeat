package org.apache.cassandra.net;
public class Message<T> { public static <T> Message<T> out(Verb verb, T payload) { return new Message<>(); } }
