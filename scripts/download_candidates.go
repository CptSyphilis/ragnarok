package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"sync"
	"time"
)

const (
	githubAPIBase = "https://api.github.com"
	maxConcurrent = 10 // Number of concurrent downloads
	rateLimit     = 300 * time.Millisecond
)

var (
	destDir = flag.String("dest", "artifacts/github_candidates", "Destination directory")
	token   = flag.String("token", "", "GitHub token (or use GITHUB_TOKEN env)")
	workers = flag.Int("workers", 10, "Number of concurrent workers")
)

// SearchQueries are the GitHub code search queries
var searchQueries = []string{
	"artifact_versions.json in:path",
	"quarantine_encrypt extension:json",
	"scan_2025 extension:json",
	"scan_ extension:json language:JSON",
	"malware scanner extension:json",
}

type SearchResult struct {
	TotalCount int `json:"total_count"`
	Items      []struct {
		Name       string `json:"name"`
		Path       string `json:"path"`
		HTMLURL    string `json:"html_url"`
		Repository struct {
			FullName string `json:"full_name"`
		} `json:"repository"`
	} `json:"items"`
}

type Candidate struct {
	Repo string
	Path string
	URL  string
}

type DownloadTask struct {
	Candidate Candidate
	LocalPath string
}

func sanitizePath(s string) string {
	// Replace invalid filename characters
	re := regexp.MustCompile(`[\\/:*?"<>|\s]`)
	return re.ReplaceAllString(s, "_")
}

func searchGitHub(ctx context.Context, client *http.Client, query string, token string) ([]Candidate, error) {
	searchURL := fmt.Sprintf("%s/search/code?q=%s&per_page=100", githubAPIBase, url.QueryEscape(query))

	req, err := http.NewRequestWithContext(ctx, "GET", searchURL, nil)
	if err != nil {
		return nil, err
	}

	req.Header.Set("Accept", "application/vnd.github.v3+json")
	req.Header.Set("User-Agent", "ragnarok-downloader")
	if token != "" {
		req.Header.Set("Authorization", "token "+token)
	}

	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		return nil, fmt.Errorf("search failed: %d %s", resp.StatusCode, string(body))
	}

	var result SearchResult
	if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
		return nil, err
	}

	candidates := make([]Candidate, 0, len(result.Items))
	for _, item := range result.Items {
		candidates = append(candidates, Candidate{
			Repo: item.Repository.FullName,
			Path: item.Path,
			URL:  item.HTMLURL,
		})
	}

	return candidates, nil
}

func downloadFile(ctx context.Context, client *http.Client, repo, path, localPath, token string) error {
	contentURL := fmt.Sprintf("%s/repos/%s/contents/%s", githubAPIBase, repo, path)

	req, err := http.NewRequestWithContext(ctx, "GET", contentURL, nil)
	if err != nil {
		return err
	}

	req.Header.Set("Accept", "application/vnd.github.v3.raw")
	req.Header.Set("User-Agent", "ragnarok-downloader")
	if token != "" {
		req.Header.Set("Authorization", "token "+token)
	}

	resp, err := client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	if resp.StatusCode != http.StatusOK {
		body, _ := io.ReadAll(resp.Body)
		return fmt.Errorf("download failed: %d %s", resp.StatusCode, string(body))
	}

	// Ensure directory exists
	dir := filepath.Dir(localPath)
	if err := os.MkdirAll(dir, 0755); err != nil {
		return err
	}

	// Write to file
	file, err := os.Create(localPath)
	if err != nil {
		return err
	}
	defer file.Close()

	_, err = io.Copy(file, resp.Body)
	return err
}

func worker(ctx context.Context, client *http.Client, tasks <-chan DownloadTask, results chan<- error, token string, wg *sync.WaitGroup, rateLimiter <-chan time.Time) {
	defer wg.Done()

	for task := range tasks {
		select {
		case <-ctx.Done():
			return
		case <-rateLimiter: // Rate limit
			err := downloadFile(ctx, client, task.Candidate.Repo, task.Candidate.Path, task.LocalPath, token)
			if err != nil {
				results <- fmt.Errorf("[%s/%s] %v", task.Candidate.Repo, task.Candidate.Path, err)
			} else {
				info, _ := os.Stat(task.LocalPath)
				size := int64(0)
				if info != nil {
					size = info.Size()
				}
				fmt.Printf("✓ %s/%s (%d bytes)\n", task.Candidate.Repo, filepath.Base(task.Candidate.Path), size)
				results <- nil
			}
		}
	}
}

func deduplicateCandidates(candidates []Candidate) []Candidate {
	seen := make(map[string]bool)
	unique := make([]Candidate, 0, len(candidates))

	for _, c := range candidates {
		key := c.Repo + ":" + c.Path
		if !seen[key] {
			seen[key] = true
			unique = append(unique, c)
		}
	}

	return unique
}

func main() {
	flag.Parse()

	// Get token from flag or environment
	authToken := *token
	if authToken == "" {
		authToken = os.Getenv("GITHUB_TOKEN")
	}
	if authToken == "" {
		// Common alternative env var used by some tools/CI
		authToken = os.Getenv("GH_TOKEN")
	}

	if authToken == "" {
		fmt.Println("Warning: No GitHub token provided. API rate limits will be strict.")
		fmt.Println("Set GITHUB_TOKEN (or GH_TOKEN) env var or use -token flag.")
		fmt.Println("If you use GitHub CLI, run: $env:GITHUB_TOKEN = (gh auth token)")
	}

	ctx := context.Background()
	client := &http.Client{Timeout: 30 * time.Second}

	// Search for candidates
	fmt.Println("Searching GitHub for candidates...")
	allCandidates := make([]Candidate, 0)

	for _, query := range searchQueries {
		fmt.Printf("  Query: %s\n", query)
		candidates, err := searchGitHub(ctx, client, query, authToken)
		if err != nil {
			fmt.Printf("  ✗ Error: %v\n", err)
			continue
		}
		fmt.Printf("  ✓ Found %d results\n", len(candidates))
		allCandidates = append(allCandidates, candidates...)
		time.Sleep(rateLimit) // Rate limit between searches
	}

	// Deduplicate
	allCandidates = deduplicateCandidates(allCandidates)
	fmt.Printf("\nTotal unique candidates: %d\n\n", len(allCandidates))

	if len(allCandidates) == 0 {
		fmt.Println("No candidates found.")
		return
	}

	// Prepare download tasks
	tasks := make(chan DownloadTask, len(allCandidates))
	results := make(chan error, len(allCandidates))

	for _, c := range allCandidates {
		repoDir := filepath.Join(*destDir, sanitizePath(c.Repo))
		localPath := filepath.Join(repoDir, sanitizePath(c.Path))
		tasks <- DownloadTask{Candidate: c, LocalPath: localPath}
	}
	close(tasks)

	// Start workers
	var wg sync.WaitGroup
	rateLimiter := time.Tick(rateLimit)

	fmt.Printf("Downloading with %d concurrent workers...\n\n", *workers)
	for i := 0; i < *workers; i++ {
		wg.Add(1)
		go worker(ctx, client, tasks, results, authToken, &wg, rateLimiter)
	}

	// Wait for completion
	go func() {
		wg.Wait()
		close(results)
	}()

	// Collect results
	successCount := 0
	errorCount := 0
	for err := range results {
		if err != nil {
			fmt.Printf("✗ %v\n", err)
			errorCount++
		} else {
			successCount++
		}
	}

	// Write index
	indexPath := filepath.Join(*destDir, "download_index.txt")
	indexFile, err := os.Create(indexPath)
	if err != nil {
		fmt.Printf("Error writing index: %v\n", err)
	} else {
		defer indexFile.Close()
		for _, c := range allCandidates {
			fmt.Fprintf(indexFile, "%s\t%s\n", c.Repo, c.Path)
		}
		fmt.Printf("\nIndex written to: %s\n", indexPath)
	}

	// Summary
	fmt.Printf("\n=== Summary ===\n")
	fmt.Printf("Total candidates: %d\n", len(allCandidates))
	fmt.Printf("Downloaded successfully: %d\n", successCount)
	fmt.Printf("Failed: %d\n", errorCount)
	fmt.Printf("Files saved to: %s\n", *destDir)
}
