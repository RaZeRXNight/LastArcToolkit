<script lang="ts">
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();
</script>

<div class="flex w-full min-w-0 flex-1 flex-col">
	{@render children()}
</div>
