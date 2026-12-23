<script>
  // Update Koma. The guided Install and Update flow (views/onboard/UpdateKoma.svelte) reads the camera and this computer's package, offers the one action, and keeps
  // Return to official firmware one click away; the work runs full screen at #/setup. One primary button, nothing beside
  // it.
  import UpdateKoma from '../onboard/UpdateKoma.svelte';
</script>

<section class="up" data-testid="update">
  <UpdateKoma />
</section>

<style>
  .up { max-width: 640px; }
</style>
