<script lang="ts">
	interface Props {
		height?: number;
		width?: number;
	}

	let { height = 400, width = 400 }: Props = $props();
</script>

<img class="c" {height} {width} src="/Ooredoooooo.png" alt="Ooredoo" data-testid="logo-image" />
