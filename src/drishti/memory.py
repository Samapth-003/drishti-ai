"""Optional, retry-safe v1 client for a SMRITI service configured by the operator."""
import hashlib
import json
from urllib.parse import urlsplit


class MemoryBridge:
    def __init__(self, endpoint, token, *, client=None):
        import httpx
        parts=urlsplit(endpoint)
        if parts.username or parts.password or parts.query or parts.fragment or parts.path not in ("","/"):
            raise ValueError("Supply only the configured service origin.")
        if parts.scheme!="https" and not (parts.scheme=="http" and parts.hostname in {"localhost","127.0.0.1","::1"}):
            raise ValueError("Use HTTPS or a loopback HTTP service.")
        if not parts.hostname or not token:
            raise ValueError("The service hostname and token are required.")
        self.origin=endpoint.rstrip("/")
        self.headers={"Authorization":"Bearer "+token}
        self.client=client or httpx.Client(timeout=4,follow_redirects=False,trust_env=False)
        self.owns_client=client is None

    def close(self):
        if self.owns_client:
            self.client.close()

    def _post(self,path,data):
        import httpx
        try:
            response=self.client.post(self.origin+path,json=data,headers=self.headers,follow_redirects=False)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError,ValueError):
            return None

    def remember(self,result):
        event={k:result.get(k) for k in ("task_id","requested_url","source_url","sha256","rendered_sha256","method",
               "retrieved_at","error","validation_status","change","steps","missing_fields","duration_ms")}
        evidence=[]
        for item in result.get("evidence",[])[:50]:
            if len(json.dumps(evidence+[item],ensure_ascii=False))>12000:
                break
            evidence.append(item)
        event.update(evidence=evidence,evidence_total=len(result.get("evidence",[])))
        data=result.get("data",{})
        if len(json.dumps(data,ensure_ascii=False))<=4500:
            event["data"]=data
        else:
            event["omitted_data_fields"]=list(data)
        payload=json.dumps(event,ensure_ascii=False,sort_keys=True)
        if len(payload)>20000:
            event.pop("data",None)
            event["evidence"]=[]
            event["omitted_data_fields"]=list(data)
            payload=json.dumps(event,ensure_ascii=False,sort_keys=True)
        record=self._post("/v1/memories",{"content":payload,"category":"episodic",
                          "idempotency_key":result["task_id"],"source":"drishti:extract:v1"})
        return {"status":"stored","memory_id":record["memory_id"]} if isinstance(record,dict) and "memory_id" in record else {"status":"unavailable"}

    def save_route(self,origin,goal,dom,path):
        content=json.dumps({"origin":origin,"goal":goal,"dom":dom,"path":path},sort_keys=True)
        key=hashlib.sha256(content.encode()).hexdigest()
        if len(content)>20000:
            return
        self._post("/v1/memories",{"content":content,"source":"drishti:route:v1","category":"procedural","idempotency_key":key})

    def route(self,origin,goal,dom):
        records=self._post("/v1/search",{"query":goal,"category":"procedural","method":"keyword","limit":10})
        for item in records if isinstance(records,list) else []:
            try:
                mem=item["memory"]
                route=json.loads(mem["content"])
                if (mem["source"]=="drishti:route:v1" and route["origin"]==origin and route["goal"]==goal and
                    route["dom"]==dom and isinstance(route["path"],list) and all(isinstance(p,str) for p in route["path"])):
                    return route["path"]
            except (KeyError, TypeError, ValueError):
                continue
        return []
