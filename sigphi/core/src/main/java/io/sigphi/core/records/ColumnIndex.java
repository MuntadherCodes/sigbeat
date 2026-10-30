package io.sigphi.core.records;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * A growable name -> column index shared by the compact rows of one node (the union of every record's keys, in
 * first-seen order, as pandas.DataFrame(rows) builds it). A row created before a column existed reads NaN there.
 */
public final class ColumnIndex {
    private final Map<String, Integer> index = new HashMap<>();
    private final List<String> names = new ArrayList<>();

    public int indexOf(String name) {
        Integer i = index.get(name);
        if (i == null) {
            i = names.size();
            index.put(name, i);
            names.add(name);
        }
        return i;
    }

    public Integer lookup(String name) { return index.get(name); }

    public int size() { return names.size(); }

    public List<String> names() { return names; }

    public static double get(double[] row, int col) { return col < row.length ? row[col] : Double.NaN; }
}
