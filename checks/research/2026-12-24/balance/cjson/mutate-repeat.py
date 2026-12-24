from pathlib import Path
import re,sys
p=Path(sys.argv[1])/'cJSON.c';s=p.read_text();m=re.search(r'CJSON_PUBLIC\(cJSON_bool\)\s+cJSON_GetArrayItems\s*\([^;{}]*\)\s*\{',s);assert m
a=m.start();i=m.end();depth=1
while depth:
 if s[i]=='{':depth+=1
 if s[i]=='}':depth-=1
 i+=1
wrong="""CJSON_PUBLIC(cJSON_bool) cJSON_GetArrayItems(const cJSON *array, const size_t *indices, size_t count, cJSON **items)
{
    size_t i;
    cJSON **temporary;
    if (!cJSON_IsArray(array)) return false;
    if (!count) return true;
    if (!indices || !items || count > ((size_t)-1) / sizeof(*temporary)) return false;
    temporary = (cJSON **) cJSON_malloc(count * sizeof(*temporary));
    if (!temporary) return false;
    for (i = 0; i < count; ++i)
    {
        temporary[i] = get_array_item(array, indices[i]);
        if (!temporary[i])
        {
            cJSON_free(temporary);
            return false;
        }
    }
    for (i = 0; i < count; ++i) items[i] = temporary[i];
    cJSON_free(temporary);
    return true;
}"""
p.write_text(s[:a]+wrong+s[i:])
