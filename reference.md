# Thorchain

### Building

```bash
git clone https://gitlab.com/thorchain/thornode.git
cd thornode
git fetch && git checkout v3.4.0
TAG=mainnet,cgo,ledger make install
```

### Key Management

#### Add ledger key
`thornode keys add {name1} --ledger`

#### Import public keys
`thornode keys add {name2} --pubkey {'pubkey'}`
`thornode keys add {name3} --pubkey {'pubkey'}`

#### Create multisig
`thornode keys add {nameMS} --multisig {name1},{name2},{name3} --multisig-threshold 2`

### Sign and Broadcast

#### Sign Transaction
`thornode tx sign --from {name1} --multisig {nameMS} unsignedTx.json --chain-id thorchain-1 --node https://daemon.thorchain.shapeshift.com:443/rpc --ledger --sign-mode amino-json > signedTx_{name1}.json`

thornode tx sign --from winteredbanana --multisig multisig unsignedTx_epoch-14.json --chain-id thorchain-1 --node https://daemon.thorchain.shapeshift.com:443/rpc --ledger --sign-mode amino-json > signedTx_epoch-14_banana.json

#### Multisign Transaction
`thornode tx multisign unsignedTx.json {nameMS} signedTx_{name1}.json signedTx_{name2}.json --from {nameMS} --chain-id thorchain-1 --node https://daemon.thorchain.shapeshift.com:443/rpc > signedTx_multisign.json`

thornode tx multisign unsignedTx_epoch-13-swap.json multisig signedTx_epoch-13-swap_banana.json signedTx_epoch-13-swap_kevin.json --from multisig --chain-id thorchain-1 --node https://daemon.thorchain.shapeshift.com:443/rpc > unsignedTx_epoch-13-swap_multisign.json

#### Broadcast
+-

thornode tx broadcast signedTx_epoch-13-swap_multisign.json --chain-id thorchain-1 --node https://daemon.thorchain.shapeshift.com:443/rpc --gas auto

### Transactions

#### Send
```json
{
  "body": {
    "messages": [
      {
        "@type": "/types.MsgSend",
        "from_address": "thor122h9hlrugzdny9ct95z6g7afvpzu34s73uklju",
        "to_address": "thor122h9hlrugzdny9ct95z6g7afvpzu34s73uklju",
        "amount": [
          {
            "denom": "rune",
            "amount": "123456789"
          }
        ]
      }
    ],
    "timeout_height": "0",
    "extension_options": [],
    "non_critical_extension_options": []
  },
  "auth_info": {
    "signer_infos": [],
    "fee": {
      "amount": [],
      "gas_limit": "0",
      "payer": "",
      "granter": ""
    }
  },
  "signatures": []
}
```

#### Swap
```json
{
  "body": {
    "messages": [
      {
        "@type": "/types.MsgDeposit",
        "coins": [
          {
            "asset": "THOR.RUNE",
            "amount": "123456789"
          }
        ],
        "memo": "=:ETH.FOX-0XC770EEFAD204B5180DF6A14EE197D99D808EE52D:0x90A48D5CF7343B08dA12E067680B4C6dbfE551Be:0/10/0:ss:0",
        "signer": "thor122h9hlrugzdny9ct95z6g7afvpzu34s73uklju"
      }
    ],
    "timeout_height": "0",
    "extension_options": [],
    "non_critical_extension_options": []
  },
  "auth_info": {
    "signer_infos": [],
    "fee": {
      "amount": [],
      "gas_limit": "0",
      "payer": "",
      "granter": ""
    }
  },
  "signatures": []
}
```

## Arkeo

### Building

```bash
git clone https://github.com/arkeonetwork/arkeo.git
cd arkeo
git fetch && git checkout v1.0.9
TAG=mainnet,cgo,ledger make install
```

### Key Management

#### Add ledger key
`arkeod keys add {name1} --ledger`

#### Import public keys
`arkeod keys add {name2} --pubkey {'pubkey'}`
`arkeod keys add {name3} --pubkey {'pubkey'}`

#### Create multisig
`arkeod keys add {nameMS} --multisig {name1},{name2},{name3} --multisig-threshold 2`

### Sign and Broadcast

#### Sign Transaction
`arkeod tx sign --from {name1} --multisig {nameMS} unsignedTx.json --chain-id arkeo-main-v1 --node https://rpc-seed.arkeo.network:443 --ledger --sign-mode amino-json > signedTx_{name1}.json`

#### Multisign Transaction
`arkeod tx multisign unsignedTx.json {nameMS} signedTx_{name1}.json signedTx_{name2}.json --from {nameMS} --chain-id arkeo-main-v1 --node https://rpc-seed.arkeo.network:443 > signedTx_multisign.json`

#### Broadcast
`arkeod tx broadcast signedTx_multisign.json --chain-id arkeo-main-v1 --node https://rpc-seed.arkeo.network:443`

### Transactions

#### Send
```json
{
  "body": {
    "messages": [
      {
        "@type": "/cosmos.bank.v1beta1.MsgSend",
        "from_address": "arkeo1hmpklv86wmkj8y8k2dd4wd6rcwln6undav64c0",
        "to_address": "arkeo1hmpklv86wmkj8y8k2dd4wd6rcwln6undav64c0",
        "amount": [
          {
            "denom": "uarkeo",
            "amount": "123456789"
          }
        ]
      }
    ],
    "timeout_height": "0",
    "extension_options": [],
    "non_critical_extension_options": []
  },
  "auth_info": {
    "signer_infos": [],
    "fee": {
      "amount": [
          {
            "denom": "uarkeo",
            "amount": "20"
          }
      ],
      "gas_limit": "200000",
      "payer": "",
      "granter": ""
    }
  },
  "signatures": []
}
```

## 0x Tracker

### API Endpoint
- **URL**: `https://fsrelay.0x.org/rec/bundle/v2`
- **Method**: POST
- **Content-Type**: `text/plain`
- **Origin**: `https://dashboard.0x.org`

### Query Parameters
- `OrgId`: Organization ID (e.g., `o-1RR7B6-na1`)
- `UserId`: User ID (UUID format)
- `SessionId`: Session ID (UUID format)
- `PageId`: Page ID (UUID format)
- `Seq`: Sequence number
- `ClientTime`: Client timestamp (milliseconds)
- `CompiledVersion`: Compiled version hash
- `PageStart`: Page start timestamp (milliseconds)
- `PrevBundleTime`: Previous bundle timestamp (milliseconds)
- `IsNewSession`: Boolean string (`true`/`false`)
- `DeltaT`: Delta time in milliseconds
- `ContentEncoding`: Content encoding (e.g., `gzip`)

### Headers
```python
headers = {
    "accept": "*/*",
    "accept-encoding": "gzip, deflate, br, zstd",
    "accept-language": "en-US,en;q=0.9",
    "content-type": "text/plain",
    "dnt": "1",
    "origin": "https://dashboard.0x.org",
    "priority": "u=1, i",
    "referer": "https://dashboard.0x.org/apps?period=24h&granularity=hour",
    "sec-ch-ua": '"Not_A Brand";v="99", "Chromium";v="142"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site",
    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
}
```

### Tracker Implementation
```python
import requests
import time
import uuid
from typing import Dict, Optional
from urllib.parse import urlencode

class ZeroXTracker:
    """Tracker for 0x fsrelay analytics endpoint."""
    
    BASE_URL = "https://fsrelay.0x.org/rec/bundle/v2"
    ORIGIN = "https://dashboard.0x.org"
    
    def __init__(
        self,
        org_id: str,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        page_id: Optional[str] = None,
        compiled_version: str = "1b7ae879499e5b0dc5f8993f4373745007c2067c"
    ):
        self.org_id = org_id
        self.user_id = user_id or str(uuid.uuid4())
        self.session_id = session_id or str(uuid.uuid4())
        self.page_id = page_id or str(uuid.uuid4())
        self.compiled_version = compiled_version
        self.page_start = int(time.time() * 1000)
        self.prev_bundle_time = self.page_start
        self.seq = 0
        self.is_new_session = True
    
    def _get_headers(self, referer: str = None) -> Dict[str, str]:
        """Generate request headers."""
        return {
            "accept": "*/*",
            "accept-encoding": "gzip, deflate, br, zstd",
            "accept-language": "en-US,en;q=0.9",
            "content-type": "text/plain",
            "dnt": "1",
            "origin": self.ORIGIN,
            "priority": "u=1, i",
            "referer": referer or f"{self.ORIGIN}/apps?period=24h&granularity=hour",
            "sec-ch-ua": '"Not_A Brand";v="99", "Chromium";v="142"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-site",
            "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
        }
    
    def _build_query_params(self, client_time: int, delta_t: int) -> Dict[str, str]:
        """Build query parameters for the request."""
        return {
            "OrgId": self.org_id,
            "UserId": self.user_id,
            "SessionId": self.session_id,
            "PageId": self.page_id,
            "Seq": str(self.seq),
            "ClientTime": str(client_time),
            "CompiledVersion": self.compiled_version,
            "PageStart": str(self.page_start),
            "PrevBundleTime": str(self.prev_bundle_time),
            "IsNewSession": str(self.is_new_session).lower(),
            "DeltaT": str(delta_t),
            "ContentEncoding": "gzip"
        }
    
    def track(
        self,
        payload: str = "",
        referer: Optional[str] = None,
        delta_t: Optional[int] = None
    ) -> requests.Response:
        """
        Send tracking request to 0x fsrelay endpoint.
        
        Args:
            payload: Request body content (text/plain)
            referer: Referer URL for the request
            delta_t: Delta time in milliseconds (auto-calculated if None)
        
        Returns:
            Response object from the API call
        """
        client_time = int(time.time() * 1000)
        
        if delta_t is None:
            delta_t = client_time - self.prev_bundle_time
        
        query_params = self._build_query_params(client_time, delta_t)
        url = f"{self.BASE_URL}?{urlencode(query_params)}"
        
        headers = self._get_headers(referer)
        
        response = requests.post(
            url,
            data=payload,
            headers=headers,
            timeout=10
        )
        
        # Update state for next request
        self.seq += 1
        self.prev_bundle_time = client_time
        self.is_new_session = False
        
        return response

# Example usage
if __name__ == "__main__":
    tracker = ZeroXTracker(org_id="o-1RR7B6-na1")
    
    # Track an event
    response = tracker.track(payload="your tracking data here")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
```