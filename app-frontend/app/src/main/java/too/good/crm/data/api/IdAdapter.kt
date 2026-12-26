package too.good.crm.data.api

import com.google.gson.TypeAdapter
import com.google.gson.stream.JsonReader
import com.google.gson.stream.JsonToken
import com.google.gson.stream.JsonWriter

/**
 * Reads the id of a related record. In lists the server sends just the id, but in the
 * details of a record it sends the related records as objects.
 * 
 * Usage: `@JsonAdapter(IdAdapter::class) val customer: Int?`
 */
class IdAdapter : TypeAdapter<Int?>() {
    
    override fun write(out: JsonWriter, value: Int?) {
        out.value(value)
    }
    
    override fun read(reader: JsonReader): Int? = when (reader.peek()) {
        JsonToken.NULL -> {
            reader.nextNull()
            null
        }
        JsonToken.BEGIN_OBJECT -> readObject(reader)
        else -> reader.nextInt()
    }
    
    private fun readObject(reader: JsonReader): Int? {
        var id: Int? = null
        reader.beginObject()
        while (reader.hasNext()) {
            if (reader.nextName() == "id" && reader.peek() == JsonToken.NUMBER) {
                id = reader.nextInt()
            } else {
                reader.skipValue()
            }
        }
        reader.endObject()
        return id
    }
}
