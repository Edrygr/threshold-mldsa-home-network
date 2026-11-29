module netbench

go 1.23

require (
	github.com/cloudflare/circl v0.0.0
	github.com/coder/websocket v1.8.15
)

require golang.org/x/sys v0.10.0 // indirect

// Upstream implementation (module path github.com/cloudflare/circl inside the Threshold-ML-DSA repo), pinned to the benchmarked commit.
replace github.com/cloudflare/circl => github.com/Threshold-ML-DSA/Threshold-ML-DSA/implementation v0.0.0-20260905090722-66e269e75dd8
