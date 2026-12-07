# IPC Messaging Protocol
ModTest expects the processes (applications being tested) to communicate with other processes and
ModTest itself using a stream messaging protocol. It by default, expects MDCS IPC Stream protocol.

Each request and response message follow the respective formats as mentioned below.

## Request
```text
<ID> <SERVICE> <ACTION>
[Header-Count (nh)]     # nh - No. of key-value header pairs
{key:value}\n (nh times)
[Payload-Length (pl)]   # pl - No. of bytes in the payload
<Payload>\n
```

## Response
```text
<ID> <STATUS> <STATUS_CODE>
[Header-Count (nh)]     # nh - No. of key-value header pairs
{key:value}\n (nh times)
[Payload-Length (pl)]   # pl - No. of bytes in the payload
<Payload>\n
```

In case, if your application uses different IPC messaging format, the protocol must be adapted
accordingly in `src/ipc.py`. ModTest otherwise assumes the message structure described above.

---
